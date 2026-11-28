from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from invoce.models import Client, Car, Order
from directory.models import CarClass

from finance.utils import get_matrix_price



# Create your views here.

def index(request): 
    # Отримуємо всі класи авто з бази
    car_classes = CarClass.objects.all()

    if request.method == 'POST':
        # Ловимо ID обраного класу авто з форми
        car_class_id = request.POST.get('car_class')
        car_class_obj = CarClass.objects.get(id=car_class_id) if car_class_id else None

        # 1. Збираємо дані з єдиної форми
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        phone = request.POST.get('phone')
        
        license_plate = request.POST.get('license_plate')
        brand = request.POST.get('brand')
        model = request.POST.get('model')
        
        description = request.POST.get('description')

        # 2. Використовуємо транзакцію для безпеки
        with transaction.atomic():
            # Крок А: Створюємо або знаходимо клієнта (якщо телефон унікальний, можна перевіряти через get_or_create)
            client, created = Client.objects.get_or_create(
                phone=phone,
                defaults={'first_name': first_name, 'last_name': last_name}
            )

            # Крок Б: Створюємо автомобіль і прив'язуємо його до цього клієнта
            car, _ = Car.objects.update_or_create(
                license_plate=license_plate,
                defaults={
                    'brand': brand,
                    'model': model,
                    'owner': client,
                    'car_class': car_class_obj
                }
            )

            # ЗАПИСУЄМО СТВОРЕНИЙ ОРДЕР У ЗМІННУ order 👇
            order = Order.objects.create(
                client=client,
                car=car,
                description=description,
                status='pending',
                stage='new'
            )

        return redirect('invoce:invoce_detail', pk=order.pk) # Перенаправлення після успіху
    context = {
        'car_classes': car_classes
            }
    return render(request, 'invoce/index.html', context)


def invoce_detail(request, pk):
    # 1. Знаходимо лише один конкретний ордер за його ID (pk)
    order = get_object_or_404(Order, pk=pk)
    jobs = order.added_jobs.all()

    jobs_with_prices = []
    total_sum = 0
    
    for job in jobs:
        # Витягуємо параметри для матриці цін із наявних зв'язків:
        car_class = order.car.car_class  # Клас авто з конкретного наряду
        element_item = job.body_element  # Деталь кузова
        operation = job.operation        # Робота
        operation_modifier = job.modifier # Модифікатор (може бути None)
        
        # Шукаємо ціну через вашу функцію
        price = get_matrix_price(
            car_class=car_class,
            element_item=element_item,
            operation=operation,
            operation_modifier=operation_modifier
        )
        
        jobs_with_prices.append({
            'job': job,
            'price': price
        })
        total_sum += price

    context = {
        'order': order,
        'jobs_with_prices': jobs_with_prices,
        'total_sum': total_sum,
        'jobs': jobs,
        'status_choices': Order.STATUS_CHOICES,
        'stage_choices': Order.STAGE_CHOICES,
    }
    return render(request, 'invoce/invoce_detail.html', context)

def invoce_list(request):
    order = Order.objects.all()
    
    context = {
        'orders': order,
            # Якщо вам на сторінці потрібні списки статусів (наприклад, для випадаючого списку зміни статусу):
        'status_choices': Order.STATUS_CHOICES,
        'stage_choices': Order.STAGE_CHOICES,
    }
    return render(request, 'invoce/invoce_list.html', context)