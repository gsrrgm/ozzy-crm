from decimal import Decimal
from django.contrib import messages
from django.db.models import Sum, F, DecimalField
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404, reverse

from main.forms import OrderForm, ServiceJobForm, SparePartForm
# from main.models import LaborCatalog, Order, JobMaterial, Client, Car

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


def order_detail(request, pk):
    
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

    order = get_object_or_404(Order, pk=pk)
    order.delete()
    messages.success(request, f"Наряд #{pk} видалено.")
    return redirect("main:order_list")


def create_order_api(request, client_pk):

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
