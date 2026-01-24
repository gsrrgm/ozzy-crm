from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.views.decorators.http import require_POST

from main.forms import CarForm, ClientForm, OrderForm
from main.models import Client, Car

# ==========================================
# 📋 СПИСКИ ТА ДЕТАЛІ
# ==========================================

def client_list(request):
    """Виводить список всіх клієнтів"""
    clients = Client.objects.prefetch_related('orders', 'cars').all()
    client_form = ClientForm()
    
    return render(request, 'main/clients/client_list.html', {
        'clients': clients, 
        'client_form': client_form
    })


def client_detail(request, pk):
    """Сторінка клієнта: його авто, замовлення та форми"""
    client = get_object_or_404(Client.objects.prefetch_related('orders', 'cars'), pk=pk)
    
    # Форма замовлення доступна тільки якщо у клієнта є авто
    if client.cars.exists():
        order_form = OrderForm(client=client) 
    else:
        order_form = None

    context = {
        'client': client,
        'total_orders': client.orders.count(),
        'car_form': CarForm(),
        'order_form': order_form,
        'cars': Car.objects.all()  # Можливо, тут треба фільтр, але залишив як було
    }
    return render(request, 'main/clients/client_detail.html', context)


# ==========================================
# ⚙️ API / ДІЇ (JSON)
# ==========================================

def create_client_api(request):
    """Створення клієнта через AJAX (модалка)"""
    if request.method == 'POST':
        form = ClientForm(request.POST)
        if form.is_valid():
            form.save()
            return JsonResponse({'success': True})
        else:
            return JsonResponse({'success': False, 'errors': form.errors}, status=400)
    
    return JsonResponse({'success': False}, status=405)


@require_POST
def delete_client_api(request, pk):
    """Видалення клієнта"""
    client = get_object_or_404(Client, pk=pk)
    client.delete()
    return JsonResponse({'success': True})


# ==========================================
# 🚗 РОБОТА З АВТО
# ==========================================

def add_car_to_client(request, pk):
    """Додавання авто конкретному клієнту"""
    client = get_object_or_404(Client, pk=pk)
    
    if request.method == 'POST':
        form = CarForm(request.POST)
        if form.is_valid():
            car = form.save(commit=False)
            car.owner = client
            car.save()
            return redirect('main:client_detail', pk=pk)
    
    return redirect('main:client_detail', pk=pk)



# from django.http import JsonResponse
# from django.shortcuts import render, get_object_or_404, redirect

# from main.forms import CarForm, ClientForm, OrderForm
# from main.models import Client, Car


# def client_list(request):
#     clients = Client.objects.prefetch_related('orders', 'cars').all()
#     client_form = ClientForm()
    
#     return render(request, 'main/client_list.html', {'clients': clients, 'client_form': client_form})


# def client_detail(request, pk):
#     client = get_object_or_404(Client.objects.prefetch_related('orders', 'cars'), pk=pk)
#     cars = Car.objects.all()
#     if client.cars.exists():
#         order_form = OrderForm(client=client) 
#     else:
#         order_form = None

#     total_orders = client.orders.count()
#     car_form = CarForm()  
#     context = {
#         'client': client,
#         'total_orders': total_orders,
#         'car_form': car_form,
#         'order_form': order_form,
#         'cars': cars
#     }
#     return render(request, 'main/client_detail.html', context)


# from django.contrib import messages

# # main/views/clients.py
# from django.http import JsonResponse # 👈 Імпортуємо це
# from django.shortcuts import get_object_or_404
# from ..forms import ClientForm
# from django.views.decorators.http import require_POST




# @require_POST # Дозволяємо тільки POST запити (безпека)
# def delete_client_api(request, pk):
#     client = get_object_or_404(Client, pk=pk)
#     client.delete()
#     return JsonResponse({'success': True})


# def create_client_api(request):
#     if request.method == 'POST':
#         form = ClientForm(request.POST)
        
#         if form.is_valid():
#             form.save()
#             # Якщо все добре - кажемо "success: True"
#             return JsonResponse({'success': True})
#         else:
#             # Якщо помилка - повертаємо список помилок і статус 400 (Bad Request)
#             return JsonResponse({'success': False, 'errors': form.errors}, status=400)
    
#     return JsonResponse({'success': False}, status=405)
    

# def add_car_to_client(request, pk):
#     client = get_object_or_404(Client, pk=pk)
    
#     if request.method == 'POST':
#         form = CarForm(request.POST)
#         if form.is_valid():
#             car = form.save(commit=False)
#             car.owner = client # Прив'язуємо авто до клієнта
#             car.save()
#             # Успіх! Повертаємось назад на сторінку клієнта
#             return redirect('main:client_detail', pk=pk)
    
#     # Якщо щось пішло не так або хтось зайшов сюди через GET - просто вертаємо назад
#     return redirect('main:client_detail', pk=pk)

# # def add_order_to_client(request, pk):
# #     client = get_object_or_404(Client, pk=pk)
    
# #     if request.method == 'POST':
# #         form = OrderForm(request.POST)
# #         if form.is_valid():
# #             order = form.save(commit=False)
# #             order.client = client # Прив'язуємо авто до клієнта
# #             order.save()
# #             # Успіх! Повертаємось назад на сторінку клієнта
# #             return redirect('main:client_detail', pk=pk)
    
# #     # Якщо щось пішло не так або хтось зайшов сюди через GET - просто вертаємо назад
# #     return redirect('main:client_detail', pk=pk)






