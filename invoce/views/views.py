import json

from django.db import transaction
from django.http import JsonResponse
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


def delete_order_job(request, pk, job_id):
    """Видалення конкретного рядка роботи з наряду"""
    job = get_object_or_404(OrderOperation, pk=job_id, order_id=pk)
    job.delete()
    return redirect("invoce:invoce_detail", pk=pk)



def api_add_works_to_order(request, pk):
    if request.method != "POST":
        return JsonResponse({"error": "Дозволено лише POST-запити"}, status=405)

    order = get_object_or_404(Order, pk=pk)

    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({"error": "Некоректний формат JSON"}, status=400)

    items = data.get("items")
    if not isinstance(items, list) or not items:
        return JsonResponse({"error": "Список робіт порожній"}, status=400)

    parsed_items = []
    op_ids = set()
    part_ids = set()
    mod_ids = set()
    skipped_count = 0

    for item in items:
        if not isinstance(item, dict):
            skipped_count += 1
            continue
        try:
            op_id = int(item.get("operation_id"))
            part_id = int(item.get("part_id"))
            raw_mod_id = item.get("modifier_id")
            mod_id = int(raw_mod_id) if raw_mod_id not in (None, "") else None
        except (TypeError, ValueError):
            skipped_count += 1
            continue

        op_ids.add(op_id)
        part_ids.add(part_id)
        if mod_id is not None:
            mod_ids.add(mod_id)
        parsed_items.append((op_id, part_id, mod_id))

    operations_map = Operation.objects.in_bulk(op_ids)
    parts_map = BodyElement.objects.select_related("location").in_bulk(part_ids)
    modifiers_map = OperationModifier.objects.in_bulk(mod_ids) if mod_ids else {}

    # Існуючі зв'язки для уникнення дублікатів
    existing_ops = set(
        OrderOperation.objects.filter(order=order).values_list(
            "operation_id", "modifier_id", "body_element_id"
        )
    )

    items_to_create = []
    for op_id, part_id, mod_id in parsed_items:
        operation = operations_map.get(op_id)
        body_element = parts_map.get(part_id)
        modifier = modifiers_map.get(mod_id) if mod_id is not None else None

        if not operation or not body_element or body_element.location is None:
            skipped_count += 1
            continue

        mod_pk = modifier.pk if modifier else None
        check_tuple = (operation.pk, mod_pk, body_element.pk)

        if check_tuple not in existing_ops:
            items_to_create.append(
                OrderOperation(
                    order=order,
                    operation=operation,
                    modifier=modifier,
                    body_element=body_element,
                    location=body_element.location,
                )
            )
            existing_ops.add(check_tuple)

    if items_to_create:
        with transaction.atomic():
            OrderOperation.objects.bulk_create(items_to_create)

    return JsonResponse(
        {
            "status": "success",
            "added_count": len(items_to_create),
            "skipped_count": skipped_count,
        }
    )


def order_constructor_view(request, pk):
    order = get_object_or_404(Order, pk=pk)

    locations = Location.objects.prefetch_related("bodyelement_set").all()
    operations = Operation.objects.select_related("category").prefetch_related("modifiers").all()

    # Словник модифікаторів для кожної операції: { "op_id": [{"id": ..., "name": ...}, ...] }
    operation_modifiers_map = {
        str(op.pk): [{"id": mod.pk, "name": mod.name} for mod in op.modifiers.all()]
        for op in operations
    }

    context = {
        "order": order,
        "locations": locations,
        "operations": operations,
        "operation_modifiers_map": operation_modifiers_map,
    }
    return render(request, "invoce/order_constructor.html", context)