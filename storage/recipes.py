from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Material, StorageMixingRecipe, StorageMixingRecipeComponent


def _q2(value: Decimal) -> Decimal:
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _q3(value: Decimal) -> Decimal:
    return Decimal(value).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def _parse_positive_decimal(raw, label: str) -> Decimal:
    try:
        dec = Decimal(str(raw).strip().replace(",", "."))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValidationError(f"Некоректне значення для «{label}».") from exc
    if dec <= 0:
        raise ValidationError(f"Значення «{label}» має бути більшим за нуль.")
    return dec


def expand_material_recipe(
    base_material: Material,
    base_quantity,
    recipe: StorageMixingRecipe | None = None,
    overrides: dict | None = None,
) -> dict:
    """Розгортає базовий матеріал і кількість за рецептом у комплект окремих SKU зі складу."""
    qty = _q3(_parse_positive_decimal(base_quantity, f"Кількість ({base_material.name})"))
    overrides = overrides or {}

    if recipe is None:
        recipe = (
            StorageMixingRecipe.objects.filter(
                base_material=base_material,
                is_active=True,
            )
            .order_by("-is_default", "id")
            .first()
        )
    elif recipe.base_material_id != base_material.pk:
        raise ValidationError("Обраний рецепт не належить до вказаного базового матеріалу.")

    rows = []
    base_unit_price = _q2(base_material.price_per_unit)
    base_line_total = _q2(qty * base_unit_price)

    rows.append(
        {
            "component_id": None,
            "role": StorageMixingRecipeComponent.ROLE_BASE,
            "role_label": "База / Основа",
            "material_id": base_material.pk,
            "material_name": base_material.name,
            "article": base_material.article,
            "unit": base_material.unit,
            "unit_display": base_material.get_unit_display(),
            "ratio": "1",
            "quantity": str(qty),
            "unit_price": f"{base_unit_price:.2f}",
            "line_total": f"{base_line_total:.2f}",
        }
    )

    if recipe is not None:
        components = list(
            recipe.components.select_related("material", "material__brand").order_by("sort_order", "id")
        )
        base_comp = next(
            (c for c in components if c.role == StorageMixingRecipeComponent.ROLE_BASE),
            None,
        )
        base_ratio = (
            Decimal(base_comp.ratio)
            if (base_comp is not None and base_comp.ratio > 0)
            else Decimal("1.000")
        )
        if base_comp is not None:
            rows[0]["ratio"] = str(base_ratio)

        override_ids = set()
        for val in overrides.values():
            if val not in (None, ""):
                try:
                    override_ids.add(int(val))
                except (TypeError, ValueError):
                    pass
        override_map = Material.objects.in_bulk(override_ids) if override_ids else {}

        for comp in components:
            if comp.role == StorageMixingRecipeComponent.ROLE_BASE:
                continue
            if comp.ratio <= 0:
                continue

            raw_ov = next(
                (overrides[k] for k in (comp.pk, str(comp.pk), comp.role) if overrides.get(k) not in (None, "")),
                None,
            )
            mat = comp.material
            if raw_ov not in (None, ""):
                try:
                    ov_mat = override_map.get(int(raw_ov))
                    if ov_mat is not None:
                        mat = ov_mat
                except (TypeError, ValueError):
                    pass

            comp_qty = _q3(qty * (Decimal(comp.ratio) / base_ratio))
            if comp_qty <= 0:
                continue
            unit_price = _q2(mat.price_per_unit)
            line_total = _q2(comp_qty * unit_price)

            rows.append(
                {
                    "component_id": comp.pk,
                    "role": comp.role,
                    "role_label": comp.get_role_display(),
                    "material_id": mat.pk,
                    "material_name": mat.name,
                    "article": mat.article,
                    "unit": mat.unit,
                    "unit_display": mat.get_unit_display(),
                    "ratio": str(comp.ratio),
                    "quantity": str(comp_qty),
                    "unit_price": f"{unit_price:.2f}",
                    "line_total": f"{line_total:.2f}",
                }
            )

    kit_total = _q2(sum((Decimal(r["line_total"]) for r in rows), Decimal("0.00")))
    return {
        "recipe_id": recipe.pk if recipe else None,
        "recipe_name": recipe.name if recipe else None,
        "ratio_unit": recipe.ratio_unit if recipe else None,
        "rows": rows,
        "kit_total": f"{kit_total:.2f}",
    }


def serialize_recipes_by_material() -> dict[str, list[dict]]:
    """Повертає словник активних рецептів по ID базового матеріалу для UI калькулятора."""
    recipes = (
        StorageMixingRecipe.objects.filter(is_active=True)
        .select_related("base_material")
        .prefetch_related("components__material")
        .order_by("base_material_id", "-is_default", "name")
    )
    grouped: dict[str, list[dict]] = {}
    for rec in recipes:
        comps = list(rec.components.all())
        base_comp = next(
            (c for c in comps if c.role == StorageMixingRecipeComponent.ROLE_BASE),
            None,
        )
        base_ratio = (
            float(base_comp.ratio)
            if (base_comp is not None and base_comp.ratio > 0)
            else 1.0
        )
        serialized_comps = []
        for c in comps:
            if c.role == StorageMixingRecipeComponent.ROLE_BASE or c.ratio <= 0:
                continue
            serialized_comps.append(
                {
                    "component_id": c.pk,
                    "role": c.role,
                    "role_label": c.get_role_display(),
                    "material_id": c.material_id,
                    "material_name": c.material.name,
                    "article": c.material.article,
                    "unit": c.material.unit,
                    "unit_display": c.material.get_unit_display(),
                    "ratio": str(c.ratio),
                    "multiplier": float(Decimal(c.ratio) / Decimal(str(base_ratio))),
                }
            )
        grouped.setdefault(str(rec.base_material_id), []).append(
            {
                "id": rec.pk,
                "name": rec.name,
                "ratio_unit": rec.ratio_unit,
                "ratio_unit_label": rec.get_ratio_unit_display(),
                "is_default": rec.is_default,
                "base_ratio": str(base_ratio),
                "components": serialized_comps,
            }
        )
    return grouped


def write_off_storage_quantities(qty_by_material_id: dict[int, Decimal]) -> list[dict]:
    """Атомарно списує окремі SKU зі складу (не змішуючи в один товар)."""
    clean_map: dict[int, Decimal] = {}
    for mat_id, raw_qty in qty_by_material_id.items():
        dec = _q3(Decimal(raw_qty))
        if dec > 0:
            clean_map[int(mat_id)] = dec

    if not clean_map:
        raise ValidationError("Немає позицій із додатною кількістю для списання зі складу.")

    updated_items = []
    with transaction.atomic():
        locked = Material.objects.select_for_update().in_bulk(clean_map.keys())
        missing = [mid for mid in clean_map if mid not in locked]
        if missing:
            raise ValidationError(f"Матеріали з ID {missing} не знайдені на складі.")

        errors = []
        for mid, need_qty in clean_map.items():
            mat = locked[mid]
            if mat.quantity < need_qty:
                errors.append(
                    f"Недостатньо «{mat.name}» ({mat.article}): потрібно {need_qty} {mat.get_unit_display()}, на складі {mat.quantity} {mat.get_unit_display()}."
                )
        if errors:
            raise ValidationError(" ".join(errors))

        for mid, need_qty in clean_map.items():
            mat = locked[mid]
            mat.quantity = _q3(mat.quantity - need_qty)
            mat.save(update_fields=["quantity"])
            updated_items.append(
                {
                    "material_id": mat.pk,
                    "article": mat.article,
                    "name": mat.name,
                    "deducted": str(need_qty),
                    "remaining": str(mat.quantity),
                }
            )

    return updated_items
