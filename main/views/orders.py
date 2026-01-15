from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Sum, F, DecimalField
from decimal import Decimal
from django.db.models.functions import Coalesce


from main.models import Order, JobMaterial, ServiceJob
from main.forms import OrderForm


# Головна сторінка
def index(request):
    return render(request, "main/index.html")


# ордер ліст
def order_list(request):
    order = Order.objects.all()
    return render(request, "main/order_list.html", {"orders": order})


# Створення наряду
def create_order(request):
    if request.method == "POST":
        form = OrderForm(request.POST)
        if form.is_valid():
            order = form.save()
            return redirect("main:order_detail", pk=order.pk)
    else:
        form = OrderForm()
    return render(request, "main/order_form.html", {"form": form})


def order_detail(request, pk):
    order = get_object_or_404(
        Order.objects.prefetch_related(
            "jobs",
            "jobs__order",
        ),
        pk=pk,
    )

    # 1. ЗВЕДЕНА ТАБЛИЦЯ (Матеріали по всьому замовленню)
    # Тут шлях: material__price_per_unit (JobMaterial -> Storage Material)
    materials_summary = JobMaterial.objects.filter(job__order=order) \
        .values('material__name', 'material__unit') \
        .annotate(
            total_quantity=Sum('quantity'),
            total_cost=Sum(
                F('quantity') * F('material__price_per_unit'), 
                output_field=DecimalField()
            )
        ) \
        .order_by('material__name')

    # 2. СПИСОК РОБІТ (З порахованою вартістю матеріалів для кожної)
    # Тут шлях довший: materials_used -> material -> price_per_unit
    jobs = ServiceJob.objects.filter(order=order).annotate(
        mat_cost=Coalesce(
            Sum(
                F('materials_used__quantity') * F('materials_used__material__price_per_unit'),
                output_field=DecimalField()
            ),
            Decimal(0), # Якщо матеріалів немає, ставимо 0
            output_field=DecimalField()
        )
    )



    
    return render(
        request,
        "main/order_detail.html",
        {
            "order": order,
            "materials_summary": materials_summary,
            "jobs": jobs,
        },
    )


def delete_order(request, pk):
    order = get_object_or_404(Order, pk=pk)
    order.delete()
    return redirect("main:order_list")
