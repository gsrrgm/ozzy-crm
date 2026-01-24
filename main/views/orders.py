from decimal import Decimal
from django.contrib import messages
from django.db.models import Sum, F, DecimalField
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404, reverse

from main.forms import OrderForm, ServiceJobForm, SparePartForm
from main.models import LaborCatalog, Order, JobMaterial, Client, Car

# ==========================================
# 🏠 ЗАГАЛЬНІ СТОРІНКИ
# ==========================================

def index(request):
    """Головна сторінка (можна перенаправити на дашборд)"""
    return render(request, "main/index.html")


def order_list(request):
    """Список всіх нарядів (архів)"""
    orders = Order.objects.select_related('car', 'client').all().order_by('-created_at')
    return render(request, "main/orders/order_list.html", {"orders": orders})


# ==========================================
# 📋 ДЕТАЛІ НАРЯДУ ТА КАЛЬКУЛЯТОР
# ==========================================

def order_detail(request, pk):
    """
    Головна сторінка наряду: вкладки, роботи, запчастини та фінанси.
    """
    # 1. Завантажуємо Ордер з усіма зв'язками (оптимізація SQL)
    catalog = LaborCatalog.objects.all()
    order = get_object_or_404(
        Order.objects.select_related('car', 'client')
                     .prefetch_related('jobs', 'jobs__materials_used', 'parts'),
        pk=pk,
    )

    # 2. Форми для модалок
    part_form = SparePartForm()
    job_form = ServiceJobForm()

    # 3. === КАЛЬКУЛЯТОР ФІНАНСІВ ===
    
    def calc_work(category_name):
        """Сума робіт по категорії"""
        return order.jobs.filter(category=category_name).aggregate(
            total=Coalesce(Sum('work_price'), Decimal(0))
        )['total']

    def calc_materials(category_name):
        """Сума матеріалів по категорії"""
        return JobMaterial.objects.filter(job__order=order, job__category=category_name).aggregate(
            total=Coalesce(
                Sum(F('quantity') * F('material__price_per_unit'), output_field=DecimalField()), 
                Decimal(0)
            )
        )['total']

    # --- Рахуємо по категоріях ---
    
    # 🎨 Фарбування
    paint_work = calc_work('painting')
    paint_mat = calc_materials('painting')
    paint_total = paint_work + paint_mat

    # 🔨 Рихтування
    body_work = calc_work('bodywork')
    body_mat = calc_materials('bodywork') 
    body_total = body_work + body_mat

    # 🔧 Арматурка
    assembly_work = calc_work('assembly')
    assembly_total = assembly_work 

    # Дефектовка
    defect_work = calc_work('defect')
    defect_total = defect_work

    # 📦 Запчастини (з окремої моделі SparePart)
    parts_total = order.parts.aggregate(
        total=Coalesce(Sum(F('price') * F('quantity'), output_field=DecimalField()), Decimal(0))
    )['total']

    # 💰 ЗАГАЛЬНА СУМА
    grand_total = paint_total + body_total + assembly_total + parts_total + defect_total

    # Збираємо словник для шаблону
    totals = {
        'defect': {'defect': defect_work, 'sum': defect_total },
        'paint': {'work': paint_work, 'mat': paint_mat, 'sum': paint_total},
        'body': {'work': body_work, 'mat': body_mat, 'sum': body_total},
        'assembly': {'work': assembly_work, 'sum': assembly_total},
        'parts': parts_total,
        'grand': grand_total
    }

    return render(request, "main/orders/order_detail.html", {
        "order": order,
        "job_form": job_form,
        "part_form": part_form,
        "totals": totals,
        "catalog": catalog
    })


def delete_order(request, pk):
    """Видалення наряду"""
    order = get_object_or_404(Order, pk=pk)
    order.delete()
    messages.success(request, f"Наряд #{pk} видалено.")
    return redirect("main:order_list")


# ==========================================
# ⚙️ API ТА СТВОРЕННЯ
# ==========================================

def create_order(request, car_id):
    """Створення наряду для конкретного авто (Стандартний спосіб)"""
    car = get_object_or_404(Car, pk=car_id)
    
    if request.method == 'POST':
        form = OrderForm(request.POST)
        if form.is_valid():
            order = form.save(commit=False)
            order.car = car
            order.client = car.owner # Автоматично підтягуємо власника
            order.save()
            return redirect('main:order_detail', pk=order.pk)
    
    return redirect('main:client_detail', pk=car.owner.pk)


def create_order_api(request, client_pk):
    """Створення наряду через API (якщо використовуєш AJAX)"""
    client = get_object_or_404(Client, pk=client_pk)
    
    if request.method == 'POST':
        form = OrderForm(request.POST)
        if form.is_valid():
            order = form.save(commit=False)
            order.client = client
            order.save()
            
            target_url = reverse('main:order_detail', args=[order.pk])
            return JsonResponse({'success': True, 'redirect_url': target_url})
        else:
            return JsonResponse({'success': False, 'errors': form.errors}, status=400)
            
    return JsonResponse({'success': False}, status=405)




# from pyexpat.errors import messages
# from django.shortcuts import render, redirect, get_object_or_404, reverse
# from django.db.models import Sum, F, DecimalField
# from django.http import JsonResponse
# from decimal import Decimal
# from django.db.models.functions import Coalesce


# from main.models import Order, JobMaterial, ServiceJob, Client
# from main.forms import OrderForm, ServiceJobForm, SparePartForm




# # Головна сторінка
# def index(request):
#     return render(request, "main/index.html")


# # ордер ліст
# def order_list(request):
#     order = Order.objects.all()
#     return render(request, "main/order_list.html", {"orders": order})



# def order_detail(request, pk):
    
#     part_form = SparePartForm()
#     job_form = ServiceJobForm()
#     order = get_object_or_404(
#         Order.objects.prefetch_related(
#             "jobs",
#             "jobs__order",
#         ),
#         pk=pk,
#     )

#     def calc_work(category_name):
#         """
#         Рахує суму поля work_price для всіх робіт певної категорії.
#         """
#         return order.jobs.filter(category=category_name).aggregate(
#             total=Coalesce(Sum('work_price'), Decimal(0)) # 🔥 Виправлено на work_price
#         )['total']

#     def calc_materials(category_name):
#         """
#         Рахує суму витрат матеріалів (кількість * ціна за одиницю)
#         для робіт певної категорії.
#         """
#         return JobMaterial.objects.filter(job__order=order, job__category=category_name).aggregate(
#             total=Coalesce(
#                 Sum(F('quantity') * F('material__price_per_unit'), output_field=DecimalField()), 
#                 Decimal(0)
#             )
#         )['total']

#     # 1. 🎨 Фарбування
#     paint_work = calc_work('painting')
#     paint_mat = calc_materials('painting')
#     paint_total = paint_work + paint_mat

#     # 2. 🔨 Рихтування
#     body_work = calc_work('bodywork')
#     body_mat = calc_materials('bodywork') 
#     body_total = body_work + body_mat

#     # 3. 🔧 Арматурка
#     assembly_work = calc_work('assembly')
#     assembly_total = assembly_work 

#     # 4. 📦 Запчастини
#     # Якщо ти використовуєш окрему модель SparePart (як ми домовлялися раніше):
#     parts_total = order.parts.aggregate(
#         total=Coalesce(Sum('price'), Decimal(0))
#     )['total']
    
#     # АБО, якщо ти все ж таки вирішив залишати запчастини в ServiceJob (категорія 'parts'), 
#     # то розкоментуй цей рядок, а верхній закоментуй:
#     # parts_total = calc_work('parts')

#     # 5. ЗАГАЛЬНА СУМА
#     grand_total = paint_total + body_total + assembly_total + parts_total

#     # Формуємо словник для шаблону
#     totals = {
#         'paint': {'work': paint_work, 'mat': paint_mat, 'sum': paint_total},
#         'body': {'work': body_work, 'mat': body_mat, 'sum': body_total},
#         'assembly': {'work': assembly_work, 'sum': assembly_total},
#         'parts': parts_total,
#         'grand': grand_total
#     }



    
#     return render(
#         request,
#         "main/order_detail.html",
#         {
#             "order": order,
#             # "materials_summary": materials_summary,
#             # "jobs": jobs,
#             "job_form": job_form,
#             "totals": totals,
#             "part_form": part_form
#         },
#     )


# def delete_order(request, pk):
#     order = get_object_or_404(Order, pk=pk)
#     order.delete()
#     return redirect("main:order_list")


# # main/views/orders.py (або де в тебе ордери)

# from ..forms import OrderForm, ServiceJobForm

# def create_order_api(request, client_pk):
#     client = get_object_or_404(Client, pk=client_pk)
    
#     if request.method == 'POST':
#         # Передаємо клієнта у форму, щоб валідація пройшла коректно
#         form = OrderForm(request.POST, client=client)
        
#         if form.is_valid():
#             order = form.save(commit=False)
#             order.client = client # Прив'язуємо клієнта
#             order.save()
#             target_url = reverse('main:order_detail', args=[order.pk])
#             # Повертаємо ID нового ордера, щоб JS міг нас туди перекинути
#             return JsonResponse({'success': True, 'redirect_url': target_url})
#         else:
#             return JsonResponse({'success': False, 'errors': form.errors}, status=400)
            
#     return JsonResponse({'success': False}, status=405)
