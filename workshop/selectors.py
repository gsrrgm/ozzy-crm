
# workshop/selectors.py
from django.db.models import Sum, F, DecimalField
from django.db.models.functions import Coalesce
from decimal import Decimal

from directory.models import Operation, OperationCategory, OperationModifier
from .models import JobMaterial

def get_modifiers_for_operation(operation_id):
    """Суто отримання даних — чистий селектор"""
    if not operation_id:
        return OperationModifier.objects.none()
    return OperationModifier.objects.filter(operation_id=operation_id).order_by('name')



def get_grouped_order_jobs(order):
    """
    Повертає структуровані дані робіт по категоріях для OrderDetail.
    Це чистий Python-словник, який легко тестувати.
    """
    categories = OperationCategory.objects.all()
    grouped_jobs = []
    
    for cat in categories:
        jobs = order.jobs.filter(category=cat).select_related('operation', 'operation_modifier', 'element_item')
        
        if jobs.exists():
            grouped_jobs.append({
                'category': cat,
                'jobs': jobs,
                'total': sum(job.price for job in jobs)
            })
    return grouped_jobs

def get_order_total_costs(order):
    """
    Повертає словник з усіма сумами замовлення.
    Централізоване місце для розрахунків.
    """
    # Рахуємо роботи
    work_total = order.jobs.aggregate(
        total=Coalesce(Sum("price"), Decimal(0), output_field=DecimalField())
    )["total"]

    # Рахуємо матеріали (одним запитом до БД)
    materials_total = JobMaterial.objects.filter(job__order=order).aggregate(
        total=Coalesce(
            Sum(F("quantity") * F("material__price_per_unit"), output_field=DecimalField()), 
            Decimal(0)
        )
    )["total"]

    return {
        "work": work_total,
        "materials": materials_total,
        "total": work_total + materials_total
    }


def get_operations_list():
    """Повертає список операцій з підтягнутими модифікаторами"""
    # Використовуємо 'modifiers', бо так вказано в related_name моделі OperationModifier
    return Operation.objects.prefetch_related('modifiers').all().order_by('name')