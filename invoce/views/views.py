from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from directory.models import (
    BodyElement,
    CarClass,
    Location,
    Operation,
    OperationModifier,
)
from invoce.models import Car, Client, Order, OrderOperation

from invoce.forms import SelectPartsForm, OrderOperationForm

from finance.utils import calculate_order_jobs
from invoce.utils import create_order_with_client_and_car


def invoce_create(request):
    car_classes = CarClass.objects.all()

    if request.method == "POST":
        # Передаємо `request.POST` у нашу утиліту invoce/utils.py, яка все збереже і поверне готовий order
        order = create_order_with_client_and_car(request.POST)

        return redirect("invoce:invoce_detail", pk=order.pk)

    context = {"car_classes": car_classes}
    return render(request, "invoce/invoce_create.html", context)


def invoce_detail(request, pk):
    order = get_object_or_404(Order, pk=pk)

    # Вся важка логіка і цикл тепер сховані в утиліті finance/utils.py
    jobs_with_prices, total_sum = calculate_order_jobs(order)

    context = {
        "order": order,
        "jobs_with_prices": jobs_with_prices,
        "total_sum": total_sum,
        "status_choices": Order.STATUS_CHOICES,
        "stage_choices": Order.STAGE_CHOICES,
    }
    return render(request, "invoce/invoce_detail.html", context)


def invoce_list(request):
    orders = Order.objects.all()
    context = {"orders": orders}
    return render(request, "invoce/invoce_list.html", context)


# --- НОВІ В'ЮХИ ДЛЯ КНОПОК-ЧЕКБОКСІВ ---


def select_parts_view(request, pk):
    order = get_object_or_404(Order, pk=pk)
    locations = Location.objects.prefetch_related('bodyelement_set').all()

    # Отримуємо ID деталей, які вже додані до цього наряду
    existing_part_ids = list(OrderOperation.objects.filter(order=order).values_list('body_element_id', flat=True))

    if request.method == 'POST':
        form = SelectPartsForm(request.POST)
        if form.is_valid():
            selected_part_ids = form.cleaned_data['parts']
            
            # 1. Перевірка: якщо нічого не вибрано, не йдемо далі
            if not selected_part_ids:
                form.add_error("parts", "Будь ласка, виберіть хоча б одну деталь.")
            else:
                # 2. Захист від дублів: прибираємо можливі повтори через set() і сортуємо для порядку
                unique_part_ids = sorted(list(set(selected_part_ids)), key=int)
                parts_str = ",".join(unique_part_ids)
                return redirect(f"/invoce/{order.pk}/add-works/?parts={parts_str}")
    else:
        form = SelectPartsForm()

    context = {
        "order": order,
        "locations": locations,
        "form": form,
        "existing_part_ids": existing_part_ids,
    }
    return render(request, "invoce/select_parts.html", context)


def select_works_view(request, pk):
    """Крок 2: Масовий вибір робіт та модифікаторів для списку деталей"""
    order = get_object_or_404(Order, pk=pk)

    parts_param = request.GET.get("parts", "") or request.POST.get("parts_hidden", "")
    part_ids = [int(p) for p in parts_param.split(",") if p.isdigit()]
    selected_parts = BodyElement.objects.filter(id__in=part_ids).select_related(
        "location"
    )
    # Словник або список вже збережених робіт для цих деталей у цьому наряді
    # Наприклад, збережемо у форматі {operation_id: modifier_id} для зручності у шаблоні
    existing_op_ids = []
    if part_ids:
        existing_op_ids = list(
            OrderOperation.objects.filter(order=order, body_element_id__in=part_ids)
            .values_list('operation_id', flat=True)
        )

    if request.method == "POST":
        # Перебираємо весь POST-запит і шукаємо відмічені роботи
        for key, value in request.POST.items():
            if key.startswith("work_"):
                op_id = key.split("_")[1]

                try:
                    operation = Operation.objects.get(pk=op_id)
                except Operation.DoesNotExist:
                    continue

                # Шукаємо модифікатор для цієї конкретної операції, якщо він був обраний
                mod_key = f"mod_{op_id}"
                modifier_id = request.POST.get(mod_key)
                modifier = (
                    OperationModifier.objects.filter(pk=modifier_id).first()
                    if modifier_id
                    else None
                )

                if not modifier:
                    modifier = OperationModifier.objects.filter(
                        name__iexact="стандарт"
                    ).first()

                # Створюємо записи для кожної обраної деталі зі списку
                for body_element in selected_parts:
                    OrderOperation.objects.update_or_create(
                        order=order,
                        operation=operation,
                        body_element=body_element,  # <-- Тільки наряд, операція та деталь шукаються в базі
                        defaults={
                            "modifier": modifier,  # <-- А от модифікатор та локація тепер у defaults
                            "location": body_element.location,
                        },
                    )

        return redirect("invoce:invoce_detail", pk=order.pk)

    # Передаємо список усіх операцій разом із їхніми модифікаторами для виведення в таблиці
    operations = (
        Operation.objects.select_related("category").prefetch_related("modifiers").all()
    )

    context = {
        "order": order,
        "selected_parts": selected_parts,
        "operations": operations,
        "parts_param": parts_param,
        "existing_op_ids": existing_op_ids,
    }
    return render(request, "invoce/select_works.html", context)


def delete_order_job(request, pk, job_id):
    """Видалення конкретного рядка роботи з наряду"""
    job = get_object_or_404(OrderOperation, pk=job_id, order_id=pk)
    job.delete()
    return redirect("invoce:invoce_detail", pk=pk)



import json
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from directory.models import BodyElement, Operation, OperationModifier
from invoce.models import Order, OrderOperation


def api_add_works_to_order(request, pk):
    if request.method != "POST":
        return JsonResponse({"error": "Only POST allowed"}, status=405)

    order = get_object_or_404(Order, pk=pk)
    data = json.loads(request.body)
    
    part_ids = data.get("parts", [])
    op_ids = data.get("operations", [])

    if not part_ids or not op_ids:
        return JsonResponse({"error": "Неповні дані"}, status=400)

    selected_parts = BodyElement.objects.filter(id__in=part_ids).select_related("location")
    operations = Operation.objects.filter(pk__in=op_ids)

    # Існуючі зв'язки (деталь + операція, незалежно від старого модифікатора)
    existing_ops = set(
        OrderOperation.objects.filter(order=order)
        .values_list('operation_id', 'body_element_id')
    )

    items_to_create = []
    for operation in operations:
        for body_element in selected_parts:
            check_tuple = (operation.pk, body_element.pk)
            
            if check_tuple not in existing_ops:
                items_to_create.append(
                    OrderOperation(
                        order=order,
                        operation=operation,
                        modifier=None,  # Стандарт за замовчуванням
                        body_element=body_element,
                        location=body_element.location
                    )
                )
                existing_ops.add(check_tuple)

    if items_to_create:
        OrderOperation.objects.bulk_create(items_to_create)

    return JsonResponse({"status": "success", "added_count": len(items_to_create)})


from django.shortcuts import get_object_or_404, render
from directory.models import Location, Operation
from invoce.models import Order


def order_constructor_view(request, pk):
    """Відображає сторінку-конструктор для масового вибору деталей і робіт через JS"""
    order = get_object_or_404(Order, pk=pk)
    
    locations = Location.objects.prefetch_related('bodyelement_set').all()
    operations = Operation.objects.select_related("category").prefetch_related("modifiers").all()

    # Отримуємо вже збережені зв'язки для цього наряду
    existing_order_ops = OrderOperation.objects.filter(order=order)
    
    # Витягуємо унікальні ID вже доданих деталей та операцій
    existing_part_ids = set(existing_order_ops.values_list('body_element_id', flat=True))
    existing_op_ids = set(existing_order_ops.values_list('operation_id', flat=True))

    context = {
        "order": order,
        "locations": locations,
        "operations": operations,
        "existing_part_ids": existing_part_ids, 
        "existing_op_ids": existing_op_ids,
    }
    return render(request, "invoce/order_constructor.html", context)