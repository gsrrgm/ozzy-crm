from decimal import Decimal
import json

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from directory.models import (
    BodyElement,
    CarClass,
    Location,
    MixingScheme,
    Operation,
    OperationCategory,
    OperationModifier,
    PaintProduct,
)
from invoce.models import (
    MaterialCalculationTemplate,
    Order,
    OrderMaterial,
    OrderOperation,
)
from storage.models import Brand, Category, Material, StorageMixingRecipe
from storage.recipes import expand_material_recipe, serialize_recipes_by_material
from storage.views import _build_ordered_categories

from finance.models import MatrixPrice
from finance.utils import calculate_order_jobs
from invoce.lookup import lookup_car
from invoce.material_calculator import (
    apply_material_template_to_order,
    extract_order_part_slots,
    save_material_template,
    save_order_materials,
    write_off_order_materials,
)
from invoce.paint_mixing import calculate_paint_mix, compute_weight_parts_for_scheme
from invoce.utils import create_order_with_client_and_car, update_order_with_client_and_car


def _apply_order_validation_errors(context, exc):
    """Заповнює контекст форми повідомленнями про помилки валідації."""
    if hasattr(exc, "message_dict"):
        field_error_map = {
            "license_plate": "plate_error",
            "vin": "vin_error",
            "year": "year_error",
            "phone": "phone_error",
            "status": "status_error",
            "stage": "stage_error",
        }
        for field, ctx_key in field_error_map.items():
            if field in exc.message_dict:
                context[ctx_key] = "; ".join(exc.message_dict[field])
    else:
        context["plate_error"] = "; ".join(exc.messages)


@login_required
def invoce_create(request):
    car_classes = CarClass.objects.all()
    context = {"car_classes": car_classes, "is_edit": False}

    if request.method == "POST":
        try:
            # Передаємо `request.POST` у нашу утиліту invoce/utils.py, яка все збереже і поверне готовий order
            order = create_order_with_client_and_car(request.POST)
            return redirect("invoce:invoce_detail", pk=order.pk)
        except ValidationError as exc:
            _apply_order_validation_errors(context, exc)
            context["form_data"] = request.POST

    return render(request, "invoce/invoce_create.html", context)


@login_required
def invoce_edit(request, pk):
    """Редагування даних клієнта, авто та статусу існуючого наряду."""
    order = get_object_or_404(
        Order.objects.select_related("client", "car", "car__car_class"),
        pk=pk,
    )
    car_classes = CarClass.objects.all()
    context = {
        "car_classes": car_classes,
        "is_edit": True,
        "order": order,
        "status_choices": Order.STATUS_CHOICES,
        "stage_choices": Order.STAGE_CHOICES,
    }

    if request.method == "POST":
        try:
            update_order_with_client_and_car(order, request.POST)
            return redirect("invoce:invoce_detail", pk=order.pk)
        except ValidationError as exc:
            _apply_order_validation_errors(context, exc)
            context["form_data"] = request.POST
    else:
        context["form_data"] = {
            "first_name": order.client.first_name,
            "last_name": order.client.last_name,
            "phone": order.client.phone,
            "vin": order.car.vin or "",
            "license_plate": order.car.license_plate or "БН",
            "brand": order.car.brand,
            "model": order.car.model,
            "car_class": str(order.car.car_class_id) if order.car.car_class_id else "",
            "year": str(order.car.year) if order.car.year else "",
            "engine_volume": order.car.engine_volume or "",
            "color": order.car.color or "",
            "status": order.status,
            "stage": order.stage,
            "description": order.description or "",
        }

    return render(request, "invoce/invoce_create.html", context)


def api_car_lookup(request):
    """Пошук даних авто (та власника з локальної бази): пріоритет за VIN, далі за держномером."""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Потрібна авторизація"}, status=401)
    if request.method != "GET":
        return JsonResponse({"error": "Дозволено лише GET-запити"}, status=405)

    vin = (request.GET.get("vin") or "").strip()
    plate = (request.GET.get("plate") or "").strip()
    if not vin and not plate:
        return JsonResponse({"error": "Вкажіть VIN-код або держномер авто."}, status=400)

    try:
        result = lookup_car(vin=vin, plate=plate)
    except ValidationError as exc:
        return JsonResponse({"error": "; ".join(exc.messages)}, status=400)

    return JsonResponse(result)


@login_required
def invoce_detail(request, pk):
    order = get_object_or_404(
        Order.objects.select_related("client", "car", "car__car_class"),
        pk=pk,
    )

    # Вся важка логіка і цикл тепер сховані в утиліті finance/utils.py
    jobs_with_prices, total_sum = calculate_order_jobs(order)

    # Групуємо позиції за роботою (операцією), у якій відображається перелік деталей і локацій
    grouped_jobs_map = {}
    for entry in jobs_with_prices:
        job = entry["job"]
        price = entry["price"]
        key = job.operation_id
        if key not in grouped_jobs_map:
            grouped_jobs_map[key] = {
                "operation": job.operation,
                "category": job.operation.category if job.operation else None,
                "jobs": [],
                "subtotal": Decimal("0"),
            }
        grouped_jobs_map[key]["jobs"].append(entry)
        grouped_jobs_map[key]["subtotal"] += price

    grouped_jobs = list(grouped_jobs_map.values())
    used_materials = list(
        order.used_materials.select_related(
            "material", "material__category", "body_element", "location"
        )
    )
    part_materials = [m for m in used_materials if m.block_type == OrderMaterial.BLOCK_PART]
    general_materials = [m for m in used_materials if m.block_type == OrderMaterial.BLOCK_GENERAL]

    context = {
        "order": order,
        "jobs_with_prices": jobs_with_prices,
        "grouped_jobs": grouped_jobs,
        "total_sum": total_sum,
        "used_materials": used_materials,
        "part_materials": part_materials,
        "general_materials": general_materials,
        "materials_total": order.materials_total,
        "has_pending_writeoff": any(not m.written_off for m in used_materials),
        "all_written_off": bool(used_materials) and all(m.written_off for m in used_materials),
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
    loc_ids = set()
    mod_ids = set()
    skipped_count = 0

    for item in items:
        if not isinstance(item, dict):
            skipped_count += 1
            continue
        try:
            op_id = int(item.get("operation_id"))
            part_id = int(item.get("part_id"))
            raw_loc_id = item.get("location_id")
            loc_id = int(raw_loc_id) if raw_loc_id not in (None, "") else None
            raw_mod_id = item.get("modifier_id")
            mod_id = int(raw_mod_id) if raw_mod_id not in (None, "") else None
        except (TypeError, ValueError):
            skipped_count += 1
            continue

        raw_price = item.get("price")
        if raw_price in (None, ""):
            price = None
        else:
            if isinstance(raw_price, bool):
                return JsonResponse({"error": "Ціна має бути цілим числом"}, status=400)
            try:
                if isinstance(raw_price, float):
                    if not raw_price.is_integer():
                        return JsonResponse({"error": "Ціна має бути цілим числом"}, status=400)
                    price = int(raw_price)
                else:
                    price = int(str(raw_price).strip())
            except (TypeError, ValueError):
                return JsonResponse({"error": "Ціна має бути цілим числом"}, status=400)
            if price < 0:
                return JsonResponse({"error": "Ціна не може бути від'ємною"}, status=400)

        op_ids.add(op_id)
        part_ids.add(part_id)
        if loc_id is not None:
            loc_ids.add(loc_id)
        if mod_id is not None:
            mod_ids.add(mod_id)
        parsed_items.append((op_id, part_id, loc_id, mod_id, price))

    operations_map = Operation.objects.in_bulk(op_ids)
    parts_map = BodyElement.objects.in_bulk(part_ids)
    locations_map = Location.objects.in_bulk(loc_ids) if loc_ids else {}
    modifiers_map = OperationModifier.objects.in_bulk(mod_ids) if mod_ids else {}
    default_modifier = OperationModifier.get_default()

    # Словник робіт наряду: ключ (operation_id, body_element_id, location_id) без modifier_id
    desired_by_key = {}
    for op_id, part_id, loc_id, mod_id, price in parsed_items:
        operation = operations_map.get(op_id)
        body_element = parts_map.get(part_id)
        location = locations_map.get(loc_id) if loc_id is not None else None
        modifier = (modifiers_map.get(mod_id) if mod_id is not None else None) or default_modifier

        if not operation or not body_element or (loc_id is not None and location is None):
            skipped_count += 1
            continue

        resolved_loc_id = location.pk if location else None
        key = (operation.pk, body_element.pk, resolved_loc_id)
        desired_by_key[key] = (operation, body_element, location, modifier, price)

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

        for key, (operation, body_element, location, modifier, price) in desired_by_key.items():
            existing_job = existing_by_key.get(key)
            new_mod_id = modifier.pk if modifier else None

            if existing_job is not None:
                if existing_job.modifier_id != new_mod_id or existing_job.price != price:
                    existing_job.modifier = modifier
                    existing_job.price = price
                    items_to_update.append(existing_job)
            else:
                items_to_create.append(
                    OrderOperation(
                        order=order,
                        operation=operation,
                        modifier=modifier,
                        body_element=body_element,
                        location=location,
                        price=price,
                    )
                )

        if sync_mode:
            for key, job in existing_by_key.items():
                if key not in desired_by_key:
                    ids_to_delete.append(job.pk)

        if ids_to_delete:
            OrderOperation.objects.filter(pk__in=ids_to_delete).delete()
        if items_to_update:
            OrderOperation.objects.bulk_update(items_to_update, ["modifier", "price"])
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


def _classify_location_zone(name):
    """Розподіляє локацію по зонах схеми авто: top, left, right, bottom або center."""
    low = (name or "").lower()
    has_left = "лів" in low or "лев" in low
    has_right = "прав" in low or ".пр" in low or low.endswith("пр") or " пр" in low
    has_front = "перед" in low or "перд" in low or "пер." in low
    has_rear = "зад" in low or "здн" in low

    if has_left and not has_right:
        return "left"
    if has_right and not has_left:
        return "right"
    if has_front and not has_rear:
        return "top"
    if has_rear and not has_front:
        return "bottom"
    return "center"


@login_required
def order_constructor_view(request, pk):
    order = get_object_or_404(
        Order.objects.select_related("car", "car__car_class"),
        pk=pk,
    )

    body_elements = BodyElement.objects.prefetch_related(
        "default_locations", "operations"
    ).all()
    locations = Location.objects.prefetch_related(
        "body_elements__operations"
    ).order_by("id")
    unassigned_parts = (
        BodyElement.objects.filter(default_locations__isnull=True)
        .prefetch_related("operations")
        .order_by("name")
    )
    operation_categories = OperationCategory.objects.prefetch_related(
        "operations", "operations__body_elements"
    ).order_by("id")
    operations = Operation.objects.select_related("category").prefetch_related("default_modifiers").all()
    default_modifier = OperationModifier.get_default()

    location_zones = {"top": [], "left": [], "center": [], "right": [], "bottom": []}
    for loc in locations:
        zone = _classify_location_zone(loc.name)
        location_zones[zone].append(loc)

    # Словник допустимих локацій для кожної деталі: { "part_id": [{"id": ..., "name": ...}, ...] }
    part_locations_map = {
        str(el.pk): [{"id": loc.pk, "name": loc.name} for loc in el.default_locations.all()]
        for el in body_elements
    }
    all_locations_list = [{"id": loc.pk, "name": loc.name} for loc in locations]

    # Словник модифікаторів для кожної операції (зі «Стандарт» першим за замовчуванням)
    operation_modifiers_map = {}
    for op in operations:
        mods_list = [{"id": default_modifier.pk, "name": default_modifier.name}]
        for mod in op.default_modifiers.all():
            if mod.pk != default_modifier.pk:
                mods_list.append({"id": mod.pk, "name": mod.name})
        operation_modifiers_map[str(op.pk)] = mods_list

    # Словник цін із матриці для класу авто цього наряду: { "op_part_mod": int_price }
    car_class = order.car.car_class if order.car else None
    matrix_prices_map = {}
    if car_class:
        for mp in MatrixPrice.objects.filter(car_class=car_class):
            mod_key = str(mp.operation_modifier_id) if mp.operation_modifier_id else str(default_modifier.pk)
            matrix_prices_map[f"{mp.operation_id}_{mp.element_item_id}_{mod_key}"] = int(round(mp.price))

    # Вже додані до наряду роботи (без дублікатів за операцією, деталлю та локацією)
    existing_items = []
    seen_keys = set()
    existing_jobs = (
        order.added_jobs.select_related(
            "body_element", "location", "operation", "operation__category"
        )
        .order_by("id")
    )
    for job in existing_jobs:
        key = (job.operation_id, job.body_element_id, job.location_id)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        mod_id = job.modifier_id or default_modifier.pk
        if job.price is not None:
            item_price = int(job.price)
        else:
            item_price = matrix_prices_map.get(
                f"{job.operation_id}_{job.body_element_id}_{mod_id}",
                matrix_prices_map.get(f"{job.operation_id}_{job.body_element_id}_{default_modifier.pk}", 0),
            )
        existing_items.append(
            {
                "part_id": job.body_element_id,
                "part_name": job.body_element.name,
                "location_id": job.location_id,
                "location_name": job.location.name if job.location else "",
                "operation_id": job.operation_id,
                "operation_name": job.operation.name,
                "category_id": job.operation.category_id,
                "category_name": job.operation.category.name if job.operation.category else "",
                "modifier_id": mod_id,
                "price": item_price,
            }
        )

    context = {
        "order": order,
        "locations": locations,
        "location_zones": location_zones,
        "unassigned_parts": unassigned_parts,
        "operation_categories": operation_categories,
        "operations": operations,
        "part_locations_map": part_locations_map,
        "all_locations_list": all_locations_list,
        "operation_modifiers_map": operation_modifiers_map,
        "default_modifier_id": default_modifier.pk,
        "matrix_prices_map": matrix_prices_map,
        "existing_items": existing_items,
    }
    return render(request, "invoce/order_constructor.html", context)


@login_required
def paint_mixing_view(request):
    """Калькулятор змішування лакофарбових матеріалів (мл / г та режим від основи)."""
    products = list(PaintProduct.objects.filter(is_active=True).order_by("category", "code"))
    schemes = list(
        MixingScheme.objects.filter(is_active=True)
        .select_related("base_product", "hardener", "reducer", "additive")
        .order_by("name")
    )

    base_products = [p for p in products if p.category in {"base", "clearcoat", "primer"}]
    hardeners = [p for p in products if p.category == "hardener"]
    reducers = [p for p in products if p.category == "reducer"]
    additives = [p for p in products if p.category == "additive"]

    schemes_payload = []
    for s in schemes:
        w_parts = compute_weight_parts_for_scheme(s)
        schemes_payload.append(
            {
                "id": s.pk,
                "name": s.name,
                "notes": s.notes,
                "base_product_id": s.base_product_id,
                "hardener_id": s.hardener_id,
                "reducer_id": s.reducer_id,
                "additive_id": s.additive_id,
                "base_parts": str(s.base_parts),
                "hardener_parts": str(s.hardener_parts),
                "reducer_parts": str(s.reducer_parts),
                "additive_parts": str(s.additive_parts),
                "weight_base_parts": w_parts["base_parts"],
                "weight_hardener_parts": w_parts["hardener_parts"],
                "weight_reducer_parts": w_parts["reducer_parts"],
                "weight_additive_parts": w_parts["additive_parts"],
            }
        )

    products_meta = {
        str(p.pk): {
            "density": str(p.density_g_cm3) if p.has_valid_density else None,
        }
        for p in products
    }

    context = {
        "base_products": base_products,
        "hardeners": hardeners,
        "reducers": reducers,
        "additives": additives,
        "schemes": schemes,
        "schemes_payload": schemes_payload,
        "products_meta": products_meta,
    }
    return render(request, "invoce/paint_mixing.html", context)


def api_paint_mix_calculate(request):
    """JSON API для розрахунку рецептури змішування ЛФМ."""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Потрібна авторизація"}, status=401)
    if request.method != "POST":
        return JsonResponse({"error": "Дозволено лише POST-запити"}, status=405)

    try:
        data = json.loads(request.body or "{}")
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({"status": "error", "error": "Некоректний формат JSON."}, status=400)

    mode = data.get("mode") or "weight"
    from_base = bool(data.get("from_base"))
    use_density = bool(data.get("use_density", True))
    target_amount = data.get("target_amount")

    raw_components = data.get("components")
    if not isinstance(raw_components, list):
        return JsonResponse({"status": "error", "error": "Некоректний список компонентів."}, status=400)

    product_ids = set()
    for comp in raw_components:
        if isinstance(comp, dict) and comp.get("product_id") not in (None, ""):
            try:
                product_ids.add(int(comp["product_id"]))
            except (TypeError, ValueError):
                return JsonResponse({"status": "error", "error": "Некоректний ID продукту."}, status=400)

    products_map = PaintProduct.objects.in_bulk(product_ids) if product_ids else {}
    resolved_components = []
    for comp in raw_components:
        if not isinstance(comp, dict):
            continue
        raw_pid = comp.get("product_id")
        pid = int(raw_pid) if raw_pid not in (None, "") else None
        resolved_components.append(
            {
                "role": comp.get("role") or "base",
                "product": products_map.get(pid) if pid is not None else None,
                "parts": comp.get("parts", 0),
            }
        )

    try:
        result = calculate_paint_mix(
            mode=mode,
            target_amount=target_amount,
            components=resolved_components,
            from_base=from_base,
            use_density=use_density,
        )
    except ValidationError as exc:
        return JsonResponse({"status": "error", "error": "; ".join(exc.messages)}, status=400)

    return JsonResponse({"status": "success", "result": result})


@login_required
def material_calculator_view(request, pk=None):
    """Калькулятор витрат матеріалів (фарба, лак, ґрунт, витратники) по наряду та складу."""
    raw_order_id = pk if pk is not None else request.GET.get("order_id")
    selected_order = None
    if raw_order_id not in (None, ""):
        selected_order = get_object_or_404(
            Order.objects.select_related("client", "car", "car__car_class"),
            pk=raw_order_id,
        )

    orders = list(
        Order.objects.select_related("client", "car").order_by("-created_at")[:200]
    )
    if selected_order and all(o.pk != selected_order.pk for o in orders):
        orders.insert(0, selected_order)

    storage_materials = list(
        Material.objects.select_related("brand", "category").order_by("category__name", "name")
    )
    materials_catalog = [
        {
            "id": m.pk,
            "name": m.name,
            "article": m.article,
            "brand": m.brand.name if m.brand else "",
            "brand_id": m.brand_id,
            "category": m.category.name if m.category else "",
            "category_id": m.category_id,
            "unit": m.unit,
            "unit_display": m.get_unit_display(),
            "price": f"{m.price_per_unit:.2f}",
            "quantity": float(m.quantity),
            "formatted_quantity": m.formatted_quantity,
            "stock_status": m.stock_status,
        }
        for m in storage_materials
    ]
    categories = _build_ordered_categories()
    category_descendants = {
        str(c.pk): [str(cid) for cid in Category.descendant_ids_for(c.pk)]
        for c in categories
    }
    brands = list(Brand.objects.annotate(material_count=Count("materials")).order_by("name"))

    part_slots = extract_order_part_slots(selected_order) if selected_order else []
    saved_block_a = []
    saved_block_b = []
    if selected_order:
        for om in selected_order.used_materials.select_related(
            "material", "body_element", "location"
        ):
            qty_str = format(Decimal(om.quantity), "f")
            if "." in qty_str:
                qty_str = qty_str.rstrip("0").rstrip(".")
            qty_str = qty_str or "0"
            payload = {
                "order_material_id": om.pk,
                "material_id": om.material_id,
                "material_name": om.material_name,
                "unit": om.unit,
                "unit_display": om.get_unit_display(),
                "quantity": qty_str,
                "unit_price": f"{om.unit_price:.2f}",
                "line_total": f"{om.line_total:.2f}",
                "written_off": om.written_off,
            }
            if om.block_type == OrderMaterial.BLOCK_PART:
                payload.update(
                    {
                        "slot_key": f"{om.body_element_id or 'none'}_{om.location_id or 'none'}",
                        "order_operation_id": om.order_operation_id,
                        "body_element_id": om.body_element_id,
                        "location_id": om.location_id,
                        "part_label": om.part_label
                        or (
                            f"{om.body_element.name} — {om.location.name}"
                            if om.body_element and om.location
                            else (om.body_element.name if om.body_element else "")
                        ),
                    }
                )
                saved_block_a.append(payload)
            else:
                saved_block_b.append(payload)

    templates = [
        {
            "id": t.pk,
            "name": t.name,
            "items_count": len(list(t.items.all())),
        }
        for t in MaterialCalculationTemplate.objects.prefetch_related("items").order_by("name")
    ]

    has_paint_slots = any(slot["is_paint"] for slot in part_slots)
    has_saved_materials = bool(saved_block_a or saved_block_b)

    recipes_by_material = serialize_recipes_by_material()

    context = {
        "selected_order": selected_order,
        "orders": orders,
        "part_slots": part_slots,
        "has_paint_slots": has_paint_slots,
        "has_saved_materials": has_saved_materials,
        "storage_materials": storage_materials,
        "materials_catalog": materials_catalog,
        "categories": categories,
        "brands": brands,
        "category_descendants": category_descendants,
        "total_materials_count": len(materials_catalog),
        "recipes_by_material": recipes_by_material,
        "saved_block_a": saved_block_a,
        "saved_block_b": saved_block_b,
        "templates": templates,
    }
    return render(request, "invoce/material_calculator.html", context)


@require_POST
def api_save_order_materials(request, pk):
    """Зберігає витрачені матеріали (із фіксованою ціною) та підсумкову суму в наряд."""
    if not request.user.is_authenticated:
        return JsonResponse({"status": "error", "error": "Потрібна авторизація"}, status=401)

    order = get_object_or_404(Order, pk=pk)
    try:
        data = json.loads(request.body or "{}")
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({"status": "error", "error": "Некоректний формат JSON."}, status=400)

    block_a = data.get("block_a") if isinstance(data.get("block_a"), list) else []
    block_b = data.get("block_b") if isinstance(data.get("block_b"), list) else []

    try:
        result = save_order_materials(order, block_a, block_b)
    except ValidationError as exc:
        return JsonResponse({"status": "error", "error": "; ".join(exc.messages)}, status=400)

    return JsonResponse({"status": "success", **result})


@require_POST
def api_save_material_template(request):
    """Створює шаблон витрат матеріалів із поточних списків Блоку А та Блоку Б."""
    if not request.user.is_authenticated:
        return JsonResponse({"status": "error", "error": "Потрібна авторизація"}, status=401)

    try:
        data = json.loads(request.body or "{}")
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({"status": "error", "error": "Некоректний формат JSON."}, status=400)

    name = data.get("name") or ""
    overwrite = bool(data.get("overwrite"))
    block_a = data.get("block_a") if isinstance(data.get("block_a"), list) else []
    block_b = data.get("block_b") if isinstance(data.get("block_b"), list) else []

    try:
        template = save_material_template(
            name=name,
            user=request.user,
            block_a_raw=block_a,
            block_b_raw=block_b,
            overwrite=overwrite,
        )
    except ValidationError as exc:
        return JsonResponse({"status": "error", "error": "; ".join(exc.messages)}, status=400)

    return JsonResponse(
        {
            "status": "success",
            "template": {
                "id": template.pk,
                "name": template.name,
                "items_count": template.items.count(),
            },
        }
    )


def api_apply_material_template(request, template_id):
    """Повертає рядки Блоку А та Блоку Б із шаблону для вибраного наряду."""
    if not request.user.is_authenticated:
        return JsonResponse({"status": "error", "error": "Потрібна авторизація"}, status=401)

    template = get_object_or_404(MaterialCalculationTemplate, pk=template_id)
    raw_order_id = request.GET.get("order_id")
    if raw_order_id in (None, "") and request.method == "POST":
        try:
            body = json.loads(request.body or "{}")
            raw_order_id = body.get("order_id")
        except (json.JSONDecodeError, TypeError):
            raw_order_id = None

    order = get_object_or_404(Order, pk=raw_order_id) if raw_order_id not in (None, "") else None
    applied = apply_material_template_to_order(template, order=order)
    return JsonResponse({"status": "success", **applied})


@require_POST
def api_delete_material_template(request, template_id):
    """Видаляє шаблон витрат матеріалів."""
    if not request.user.is_authenticated:
        return JsonResponse({"status": "error", "error": "Потрібна авторизація"}, status=401)

    template = get_object_or_404(MaterialCalculationTemplate, pk=template_id)
    template.delete()
    return JsonResponse({"status": "success"})


def api_expand_material_recipe(request):
    """Повертає розгорнутий комплект компонентів рецепта та суму за цінами складу."""
    if not request.user.is_authenticated:
        return JsonResponse({"status": "error", "error": "Потрібна авторизація"}, status=401)

    if request.method == "POST":
        try:
            data = json.loads(request.body or "{}")
        except (json.JSONDecodeError, TypeError):
            return JsonResponse({"status": "error", "error": "Некоректний формат JSON."}, status=400)
    else:
        data = request.GET

    raw_mat_id = data.get("material_id")
    if raw_mat_id in (None, ""):
        return JsonResponse({"status": "error", "error": "Вкажіть базовий матеріал."}, status=400)

    base_material = get_object_or_404(Material, pk=raw_mat_id)
    raw_recipe_id = data.get("recipe_id")
    recipe = (
        get_object_or_404(StorageMixingRecipe, pk=raw_recipe_id)
        if raw_recipe_id not in (None, "")
        else None
    )
    overrides = data.get("overrides") if isinstance(data.get("overrides"), dict) else {}
    quantity = data.get("quantity", "1")

    try:
        expanded = expand_material_recipe(
            base_material=base_material,
            base_quantity=quantity,
            recipe=recipe,
            overrides=overrides,
        )
    except ValidationError as exc:
        return JsonResponse({"status": "error", "error": "; ".join(exc.messages)}, status=400)

    return JsonResponse({"status": "success", **expanded})


@require_POST
def api_write_off_order_materials(request, pk):
    """Списує збережені матеріали наряду зі складу окремими SKU."""
    if not request.user.is_authenticated:
        return JsonResponse({"status": "error", "error": "Потрібна авторизація"}, status=401)

    order = get_object_or_404(Order, pk=pk)
    try:
        result = write_off_order_materials(order)
    except ValidationError as exc:
        return JsonResponse({"status": "error", "error": "; ".join(exc.messages)}, status=400)

    return JsonResponse({"status": "success", **result})