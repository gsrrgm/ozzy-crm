from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import transaction

from directory.models import BodyElement, Location
from invoce.models import (
    MaterialCalculationTemplate,
    MaterialTemplateItem,
    Order,
    OrderMaterial,
    OrderOperation,
)
from storage.models import Material
from storage.recipes import write_off_storage_quantities


PAINT_KEYWORDS = (
    "фарб",
    "крас",
    "лак",
    "ґрунт",
    "грунт",
    "маляр",
    "перех",
    "полір",
    "структур",
    "антиграв",
    "шпатл",
    "шпакл",
)


def _q2(value: Decimal) -> Decimal:
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _q3(value: Decimal) -> Decimal:
    return Decimal(value).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def _parse_decimal(raw, label: str, min_value: Decimal = Decimal("0")) -> Decimal:
    if raw in (None, ""):
        return Decimal("0")
    try:
        dec = Decimal(str(raw).strip().replace(",", "."))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValidationError(f"Некоректне числове значення для «{label}».") from exc
    if dec < min_value:
        raise ValidationError(f"Значення «{label}» не може бути меншим за {min_value}.")
    return dec


def is_paint_related_operation(operation) -> bool:
    """Визначає, чи належить операція або її категорія до фарбування/підготовки поверхні."""
    if not operation:
        return False
    op_name = (operation.name or "").lower()
    cat_name = (operation.category.name or "").lower() if operation.category else ""
    combined = f"{op_name} {cat_name}"
    return any(kw in combined for kw in PAINT_KEYWORDS)


def extract_order_part_slots(order: Order) -> list[dict]:
    """Повертає унікальні позиції деталей наряду для Блоку А (з ознакою фарбування)."""
    jobs = (
        order.added_jobs.select_related(
            "body_element", "location", "operation", "operation__category"
        )
        .order_by("id")
    )
    slots_map: dict[str, dict] = {}
    for job in jobs:
        slot_key = f"{job.body_element_id}_{job.location_id or 'none'}"
        if slot_key not in slots_map:
            part_label = (
                f"{job.body_element.name} — {job.location.name}"
                if job.location
                else job.body_element.name
            )
            slots_map[slot_key] = {
                "slot_key": slot_key,
                "order_operation_id": job.pk,
                "body_element_id": job.body_element_id,
                "location_id": job.location_id,
                "part_label": part_label,
                "operations": [],
                "is_paint": False,
            }
        slot = slots_map[slot_key]
        op_name = job.operation.name if job.operation else ""
        if op_name and op_name not in slot["operations"]:
            slot["operations"].append(op_name)
        if is_paint_related_operation(job.operation):
            slot["is_paint"] = True

    return list(slots_map.values())


def _normalize_entries(
    raw_items: list,
    block_type: str,
    materials_map: dict[int, Material],
    bodies_map: dict[int, BodyElement],
    locations_map: dict[int, Location],
    order_ops_map: dict[int, OrderOperation],
    existing_snapshot_map: dict[int, OrderMaterial] | None = None,
) -> list[dict]:
    normalized = []
    for idx, raw in enumerate(raw_items or []):
        if not isinstance(raw, dict):
            continue
        raw_mat_id = raw.get("material_id")
        if raw_mat_id in (None, ""):
            continue
        try:
            mat_id = int(raw_mat_id)
        except (TypeError, ValueError) as exc:
            raise ValidationError("Некоректний ID матеріалу.") from exc

        material = materials_map.get(mat_id)
        if material is None:
            raise ValidationError(f"Матеріал із ID {mat_id} не знайдено на складі.")

        qty = _q3(_parse_decimal(raw.get("quantity"), f"Кількість ({material.name})"))
        if qty <= 0:
            continue

        # Якщо рядок уже був збережений із цим же матеріалом і не змінювався на новий,
        # або беремо актуальну ціну зі складу storage.
        existing_id = raw.get("order_material_id")
        existing_obj = None
        if existing_snapshot_map and existing_id not in (None, ""):
            try:
                existing_obj = existing_snapshot_map.get(int(existing_id))
            except (TypeError, ValueError):
                existing_obj = None

        if (
            existing_obj is not None
            and existing_obj.material_id == material.pk
            and not raw.get("refresh_price")
        ):
            unit_price = _q2(existing_obj.unit_price)
        else:
            unit_price = _q2(material.price_per_unit)

        line_total = _q2(qty * unit_price)

        body_el = None
        loc = None
        order_op = None
        part_label = ""
        if block_type == OrderMaterial.BLOCK_PART:
            raw_op_id = raw.get("order_operation_id")
            if raw_op_id not in (None, ""):
                try:
                    order_op = order_ops_map.get(int(raw_op_id))
                except (TypeError, ValueError):
                    order_op = None

            raw_be_id = raw.get("body_element_id")
            if raw_be_id not in (None, ""):
                try:
                    body_el = bodies_map.get(int(raw_be_id))
                except (TypeError, ValueError):
                    body_el = None
            if body_el is None and order_op is not None:
                body_el = order_op.body_element

            raw_loc_id = raw.get("location_id")
            if raw_loc_id not in (None, ""):
                try:
                    loc = locations_map.get(int(raw_loc_id))
                except (TypeError, ValueError):
                    loc = None
            if loc is None and order_op is not None:
                loc = order_op.location

            if body_el is not None:
                part_label = f"{body_el.name} — {loc.name}" if loc else body_el.name
            else:
                part_label = (raw.get("part_label") or "").strip()[:160]

        normalized.append(
            {
                "block_type": block_type,
                "order_operation": order_op,
                "body_element": body_el,
                "location": loc,
                "part_label": part_label,
                "material": material,
                "material_name": material.name,
                "unit": material.unit,
                "quantity": qty,
                "unit_price": unit_price,
                "line_total": line_total,
                "sort_order": idx,
            }
        )
    return normalized


def _collect_refs_and_normalize(
    block_a_raw: list,
    block_b_raw: list,
    order: Order | None = None,
) -> tuple[list[dict], list[dict]]:
    all_raw = list(block_a_raw or []) + list(block_b_raw or [])
    mat_ids = set()
    be_ids = set()
    loc_ids = set()
    op_ids = set()
    for r in all_raw:
        if not isinstance(r, dict):
            continue
        for key, target in (
            ("material_id", mat_ids),
            ("body_element_id", be_ids),
            ("location_id", loc_ids),
            ("order_operation_id", op_ids),
        ):
            val = r.get(key)
            if val not in (None, ""):
                try:
                    target.add(int(val))
                except (TypeError, ValueError):
                    pass

    materials_map = Material.objects.in_bulk(mat_ids) if mat_ids else {}
    bodies_map = BodyElement.objects.in_bulk(be_ids) if be_ids else {}
    locations_map = Location.objects.in_bulk(loc_ids) if loc_ids else {}
    order_ops_map = (
        OrderOperation.objects.select_related("body_element", "location").in_bulk(op_ids)
        if op_ids and order is not None
        else {}
    )
    if order is not None:
        order_ops_map = {
            k: v for k, v in order_ops_map.items() if v.order_id == order.pk
        }
        existing_snapshot_map = {
            om.pk: om for om in order.used_materials.all()
        }
    else:
        existing_snapshot_map = {}

    norm_a = _normalize_entries(
        block_a_raw,
        OrderMaterial.BLOCK_PART,
        materials_map,
        bodies_map,
        locations_map,
        order_ops_map,
        existing_snapshot_map,
    )
    norm_b = _normalize_entries(
        block_b_raw,
        OrderMaterial.BLOCK_GENERAL,
        materials_map,
        bodies_map,
        locations_map,
        order_ops_map,
        existing_snapshot_map,
    )
    return norm_a, norm_b


def calculate_material_totals(block_a_items: list[dict], block_b_items: list[dict]) -> dict:
    """Обчислює підсумки по Блоку А, Блоку Б та загальну суму матеріалів."""
    block_a_total = _q2(sum((item["line_total"] for item in block_a_items), Decimal("0.00")))
    block_b_total = _q2(sum((item["line_total"] for item in block_b_items), Decimal("0.00")))
    grand_total = _q2(block_a_total + block_b_total)
    return {
        "block_a_total": block_a_total,
        "block_b_total": block_b_total,
        "materials_total": grand_total,
    }


def save_order_materials(
    order: Order,
    block_a_raw: list,
    block_b_raw: list,
    preserve_written_off: bool = False,
) -> dict:
    """Зберігає витрачені матеріали (із зафіксованою ціною) та суму матеріалів у наряд."""
    with transaction.atomic():
        skip_ids = set()
        if preserve_written_off:
            written_off_ids = set(
                order.used_materials.filter(written_off=True).values_list("id", flat=True)
            )
            for raw in list(block_a_raw or []) + list(block_b_raw or []):
                if isinstance(raw, dict) and raw.get("order_material_id") not in (None, ""):
                    try:
                        om_id = int(raw["order_material_id"])
                        if om_id in written_off_ids:
                            skip_ids.add(om_id)
                    except (TypeError, ValueError):
                        pass

        raw_a_filtered = [
            r for r in (block_a_raw or [])
            if not (isinstance(r, dict) and r.get("order_material_id") in skip_ids)
            and not (
                isinstance(r, dict)
                and str(r.get("order_material_id") or "").isdigit()
                and int(r["order_material_id"]) in skip_ids
            )
        ]
        raw_b_filtered = [
            r for r in (block_b_raw or [])
            if not (isinstance(r, dict) and r.get("order_material_id") in skip_ids)
            and not (
                isinstance(r, dict)
                and str(r.get("order_material_id") or "").isdigit()
                and int(r["order_material_id"]) in skip_ids
            )
        ]
        # Нормалізуємо до delete(), щоб для редагованих позицій збереглася зафіксована unit_price
        fresh_a, fresh_b = _collect_refs_and_normalize(raw_a_filtered, raw_b_filtered, order=order)

        if preserve_written_off:
            order.used_materials.filter(written_off=False).delete()
        else:
            order.used_materials.all().delete()

        to_create = [
            OrderMaterial(
                order=order,
                block_type=item["block_type"],
                order_operation=item["order_operation"],
                body_element=item["body_element"],
                location=item["location"],
                part_label=item["part_label"],
                material=item["material"],
                material_name=item["material_name"],
                unit=item["unit"],
                quantity=item["quantity"],
                unit_price=item["unit_price"],
                line_total=item["line_total"],
                written_off=False,
                sort_order=item["sort_order"],
            )
            for item in (fresh_a + fresh_b)
        ]
        if to_create:
            OrderMaterial.objects.bulk_create(to_create)

        all_saved = list(order.used_materials.all())
        block_a_total = _q2(
            sum(
                (m.line_total for m in all_saved if m.block_type == OrderMaterial.BLOCK_PART),
                Decimal("0.00"),
            )
        )
        block_b_total = _q2(
            sum(
                (m.line_total for m in all_saved if m.block_type == OrderMaterial.BLOCK_GENERAL),
                Decimal("0.00"),
            )
        )
        materials_total = _q2(block_a_total + block_b_total)
        order.materials_total = materials_total
        order.save(update_fields=["materials_total", "updated_at"])

    return {
        "block_a_total": f"{block_a_total:.2f}",
        "block_b_total": f"{block_b_total:.2f}",
        "materials_total": f"{materials_total:.2f}",
        "saved_count": len(all_saved),
    }


def write_off_order_materials(order: Order) -> dict:
    """Списує зі складу окремі SKU (база, затверджувач, розчинник, витратники) для наряду."""
    with transaction.atomic():
        pending_items = list(
            order.used_materials.select_for_update()
            .filter(written_off=False)
            .order_by("id")
        )
        if not pending_items:
            raise ValidationError("У наряді немає несписаних матеріалів для списання зі складу.")

        qty_by_material: dict[int, Decimal] = {}
        for item in pending_items:
            if item.quantity <= 0:
                continue
            qty_by_material[item.material_id] = (
                qty_by_material.get(item.material_id, Decimal("0.000")) + Decimal(item.quantity)
            )

        deducted_skus = write_off_storage_quantities(qty_by_material)
        order.used_materials.filter(pk__in=[p.pk for p in pending_items]).update(written_off=True)

    return {
        "written_off_count": len(pending_items),
        "deducted_skus": deducted_skus,
    }


def save_material_template(
    name: str,
    user,
    block_a_raw: list,
    block_b_raw: list,
    overwrite: bool = False,
) -> MaterialCalculationTemplate:
    """Зберігає набір матеріалів Блоку А і Блоку Б як шаблон для нових нарядів."""
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValidationError("Вкажіть назву шаблону.")

    norm_a, norm_b = _collect_refs_and_normalize(block_a_raw, block_b_raw, order=None)
    if not norm_a and not norm_b:
        raise ValidationError("Додайте хоча б один матеріал із кількістю > 0 перед збереженням шаблону.")

    existing = MaterialCalculationTemplate.objects.filter(name__iexact=clean_name).first()
    if existing and not overwrite:
        raise ValidationError(f"Шаблон «{clean_name}» уже існує. Оберіть іншу назву.")

    with transaction.atomic():
        if existing:
            template = existing
            template.items.all().delete()
        else:
            template = MaterialCalculationTemplate.objects.create(
                name=clean_name,
                created_by=user if (user and getattr(user, "is_authenticated", False)) else None,
            )

        MaterialTemplateItem.objects.bulk_create(
            [
                MaterialTemplateItem(
                    template=template,
                    block_type=item["block_type"],
                    body_element=item["body_element"],
                    location=item["location"],
                    material=item["material"],
                    quantity=item["quantity"],
                    sort_order=item["sort_order"],
                )
                for item in (norm_a + norm_b)
            ]
        )

    return template


def apply_material_template_to_order(
    template: MaterialCalculationTemplate,
    order: Order | None = None,
) -> dict:
    """Повертає рядки Блоку А та Блоку Б із шаблону з актуальними цінами зі складу."""
    items = list(
        template.items.select_related("material", "material__brand", "body_element", "location")
        .order_by("block_type", "sort_order", "id")
    )

    slots = extract_order_part_slots(order) if order is not None else []
    slots_by_exact = {(s["body_element_id"], s["location_id"]): s for s in slots}
    slots_by_body: dict[int, list[dict]] = {}
    for s in slots:
        slots_by_body.setdefault(s["body_element_id"], []).append(s)

    block_a_rows = []
    block_b_rows = []
    matched_count = 0
    skipped_part_rows = 0

    for item in items:
        mat = item.material
        unit_price = _q2(mat.price_per_unit)
        qty = _q3(item.quantity)
        line_total = _q2(qty * unit_price)

        base_payload = {
            "material_id": mat.pk,
            "material_name": mat.name,
            "unit": mat.unit,
            "unit_display": mat.get_unit_display(),
            "quantity": str(qty),
            "unit_price": f"{unit_price:.2f}",
            "line_total": f"{line_total:.2f}",
        }

        if item.block_type == OrderMaterial.BLOCK_GENERAL:
            block_b_rows.append(base_payload)
            matched_count += 1
            continue

        # Блок А: якщо обраний наряд — зіставляємо з його деталями
        if order is not None:
            matched_slot = slots_by_exact.get((item.body_element_id, item.location_id))
            if matched_slot is None and item.body_element_id:
                candidates = slots_by_body.get(item.body_element_id, [])
                if candidates:
                    matched_slot = candidates[0]

            if matched_slot is None:
                skipped_part_rows += 1
                continue

            block_a_rows.append(
                {
                    **base_payload,
                    "slot_key": matched_slot["slot_key"],
                    "order_operation_id": matched_slot["order_operation_id"],
                    "body_element_id": matched_slot["body_element_id"],
                    "location_id": matched_slot["location_id"],
                    "part_label": matched_slot["part_label"],
                }
            )
            matched_count += 1
        else:
            part_label = (
                f"{item.body_element.name} — {item.location.name}"
                if item.body_element and item.location
                else (item.body_element.name if item.body_element else "")
            )
            block_a_rows.append(
                {
                    **base_payload,
                    "slot_key": f"{item.body_element_id or 'none'}_{item.location_id or 'none'}",
                    "order_operation_id": None,
                    "body_element_id": item.body_element_id,
                    "location_id": item.location_id,
                    "part_label": part_label,
                }
            )
            matched_count += 1

    return {
        "template_id": template.pk,
        "template_name": template.name,
        "block_a": block_a_rows,
        "block_b": block_b_rows,
        "matched_count": matched_count,
        "skipped_part_rows": skipped_part_rows,
    }
