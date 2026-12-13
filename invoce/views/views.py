import json

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from directory.models import (
    BodyElement,
    CarClass,
    Location,
    Operation,
    OperationCategory,
    OperationModifier,
)
from invoce.models import Order, OrderOperation

from finance.utils import calculate_order_jobs
from invoce.utils import create_order_with_client_and_car


@login_required
def invoce_create(request):
    car_classes = CarClass.objects.all()

    if request.method == "POST":
        # Передаємо `request.POST` у нашу утиліту invoce/utils.py, яка все збереже і поверне готовий order
        order = create_order_with_client_and_car(request.POST)

        return redirect("invoce:invoce_detail", pk=order.pk)

    context = {"car_classes": car_classes}
    return render(request, "invoce/invoce_create.html", context)


@login_required
def invoce_detail(request, pk):
    order = get_object_or_404(
        Order.objects.select_related("client", "car", "car__car_class"),
        pk=pk,
    )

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


@login_required
def invoce_list(request):
    orders = Order.objects.select_related("car", "client").order_by("-created_at")
    context = {"orders": orders}
    return render(request, "invoce/invoce_list.html", context)


@login_required
@require_POST
def delete_order_job(request, pk, job_id):
    """Видалення конкретного рядка роботи з наряду"""
    job = get_object_or_404(OrderOperation, pk=job_id, order_id=pk)
    job.delete()
    return redirect("invoce:invoce_detail", pk=pk)


def api_add_works_to_order(request, pk):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Потрібна авторизація"}, status=401)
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

    # Словник існуючих робіт наряду: ключ (operation_id, body_element_id, location_id) без modifier_id
    desired_by_key = {}
    for op_id, part_id, mod_id in parsed_items:
        operation = operations_map.get(op_id)
        body_element = parts_map.get(part_id)
        modifier = modifiers_map.get(mod_id) if mod_id is not None else None

        if not operation or not body_element or body_element.location is None:
            skipped_count += 1
            continue

        key = (operation.pk, body_element.pk, body_element.location_id)
        desired_by_key[key] = (operation, body_element, body_element.location, modifier)

    sync_mode = bool(data.get("sync"))
    items_to_create = []
    items_to_update = []
    ids_to_delete = []

    with transaction.atomic():
        existing_by_key = {}
        for job in OrderOperation.objects.filter(order=order).order_by("id"):
            key = (job.operation_id, job.body_element_id, job.location_id)
            if key in existing_by_key:
                # Прибираємо старі дублікати, якщо вони з'явилися раніше
                ids_to_delete.append(job.pk)
            else:
                existing_by_key[key] = job

        for key, (operation, body_element, location, modifier) in desired_by_key.items():
            existing_job = existing_by_key.get(key)
            new_mod_id = modifier.pk if modifier else None

            if existing_job is not None:
                if existing_job.modifier_id != new_mod_id:
                    existing_job.modifier = modifier
                    items_to_update.append(existing_job)
            else:
                items_to_create.append(
                    OrderOperation(
                        order=order,
                        operation=operation,
                        modifier=modifier,
                        body_element=body_element,
                        location=location,
                    )
                )

        if sync_mode:
            for key, job in existing_by_key.items():
                if key not in desired_by_key:
                    ids_to_delete.append(job.pk)

        if ids_to_delete:
            OrderOperation.objects.filter(pk__in=ids_to_delete).delete()
        if items_to_update:
            OrderOperation.objects.bulk_update(items_to_update, ["modifier"])
        if items_to_create:
            OrderOperation.objects.bulk_create(items_to_create)

    return JsonResponse(
        {
            "status": "success",
            "added_count": len(items_to_create),
            "updated_count": len(items_to_update),
            "deleted_count": len(ids_to_delete),
            "skipped_count": skipped_count,
        }
    )


@login_required
def order_constructor_view(request, pk):
    order = get_object_or_404(Order, pk=pk)

    locations = Location.objects.prefetch_related("bodyelement_set").all()
    operation_categories = OperationCategory.objects.all()
    operations = Operation.objects.select_related("category").prefetch_related("modifiers").all()

    # Словник модифікаторів для кожної операції: { "op_id": [{"id": ..., "name": ...}, ...] }
    operation_modifiers_map = {
        str(op.pk): [{"id": mod.pk, "name": mod.name} for mod in op.modifiers.all()]
        for op in operations
    }

    # Вже додані до наряду роботи (без дублікатів за операцією, деталлю та локацією)
    existing_items = []
    seen_keys = set()
    existing_jobs = (
        order.added_jobs.select_related("body_element", "location", "operation")
        .order_by("id")
    )
    for job in existing_jobs:
        key = (job.operation_id, job.body_element_id, job.location_id)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        existing_items.append(
            {
                "part_id": job.body_element_id,
                "part_name": job.body_element.name,
                "location_id": job.location_id,
                "location_name": job.location.name if job.location else "",
                "operation_id": job.operation_id,
                "operation_name": job.operation.name,
                "category_id": job.operation.category_id,
                "modifier_id": job.modifier_id,
            }
        )

    context = {
        "order": order,
        "locations": locations,
        "operation_categories": operation_categories,
        "operations": operations,
        "operation_modifiers_map": operation_modifiers_map,
        "existing_items": existing_items,
    }
    return render(request, "invoce/order_constructor.html", context)