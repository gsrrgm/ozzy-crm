from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.core.exceptions import ValidationError

from directory.models import PaintProduct

ROLE_LABELS = {
    "base": "Основа (продукт)",
    "hardener": "Затверджувач",
    "reducer": "Розчинник / Розріджувач",
    "additive": "Добавка",
}


def _q1(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def _q3(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def _format_part(val: Decimal) -> str:
    q = _q1(val)
    if q == q.to_integral():
        return str(int(q))
    return str(q.normalize())


def compute_weight_parts_for_scheme(scheme) -> dict[str, str]:
    """
    Перераховує об'ємні частки схеми змішування на співвідношення за питомою вагою
    відносно основного продукту: p_weight = p_vol * (rho_i / rho_base).
    """
    base_prod = getattr(scheme, "base_product", None)
    base_density = (
        Decimal(base_prod.density_g_cm3)
        if (base_prod is not None and base_prod.has_valid_density)
        else None
    )

    def _calc(product, vol_parts) -> str:
        parts_dec = Decimal(vol_parts or 0)
        if parts_dec <= 0 or product is None:
            return "0"
        if base_density is not None and product.has_valid_density:
            converted = parts_dec * (Decimal(product.density_g_cm3) / base_density)
            return _format_part(converted)
        return _format_part(parts_dec)

    return {
        "base_parts": _format_part(Decimal(scheme.base_parts or 0)),
        "hardener_parts": _calc(getattr(scheme, "hardener", None), scheme.hardener_parts),
        "reducer_parts": _calc(getattr(scheme, "reducer", None), scheme.reducer_parts),
        "additive_parts": _calc(getattr(scheme, "additive", None), scheme.additive_parts),
    }


def parse_positive_decimal(raw_val, field_label: str, allow_zero: bool = False) -> Decimal:
    """Безпечно конвертує число з комою/крапкою у Decimal."""
    if raw_val is None or str(raw_val).strip() == "":
        if allow_zero:
            return Decimal("0")
        raise ValidationError(f"Вкажіть значення для поля «{field_label}».")
    cleaned = str(raw_val).strip().replace(" ", "").replace(",", ".")
    try:
        dec = Decimal(cleaned)
    except (InvalidOperation, ValueError) as exc:
        raise ValidationError(f"Некоректне число для поля «{field_label}».") from exc
    if allow_zero:
        if dec < 0:
            raise ValidationError(f"Поле «{field_label}» не може бути від'ємним.")
    else:
        if dec <= 0:
            raise ValidationError(f"Поле «{field_label}» має бути більшим за нуль.")
    return dec


def calculate_paint_mix(
    *,
    mode: str,
    target_amount,
    components: list[dict],
    from_base: bool = False,
    use_density: bool = True,
) -> dict:
    """
    Розраховує рецептуру змішування ЛФМ:
    - mode="volume": target_amount у мілілітрах (мл) -> V_i = V_total * w_i, m_i = V_i * rho_i
    - mode="weight": target_amount у грамах (г) -> V_total = M / sum(w_i * rho_i), m_i = V_total * w_i * rho_i
    - from_base=True: target_amount є вже налитою кількістю основи (мл або г відповідно до mode);
      розраховує скільки додати кожного наступного компонента + накопичувальні показання ваг.
    - use_density=False: прямий пропорційний розрахунок від частки без прив'язки до густини.
    """
    norm_mode = (mode or "volume").strip().lower()
    if norm_mode not in {"volume", "weight"}:
        raise ValidationError("Непідтримуваний режим розрахунку (очікується 'volume' або 'weight').")

    amount = parse_positive_decimal(
        target_amount,
        "Кількість основи" if from_base else "Бажана кількість",
        allow_zero=False,
    )

    active: list[dict] = []
    missing_density_errors: list[str] = []

    for item in components:
        role = item.get("role") or "base"
        product: PaintProduct | None = item.get("product")
        parts = parse_positive_decimal(
            item.get("parts", 0),
            f"Частка ({ROLE_LABELS.get(role, role)})",
            allow_zero=True,
        )

        if parts <= 0:
            continue
        if product is None:
            raise ValidationError(
                f"Оберіть продукт для компонента «{ROLE_LABELS.get(role, role)}» або обнуліть його частку."
            )
        if use_density and not product.has_valid_density:
            missing_density_errors.append(
                f"«{product.code} — {product.name}» (густина не задана або дорівнює 0.000)"
            )
            continue

        product_density = (
            Decimal(product.density_g_cm3)
            if product.has_valid_density
            else Decimal("1.000")
        )
        density_val = (
            product_density
            if use_density
            else Decimal("1.000")
        )

        active.append(
            {
                "role": role,
                "role_label": ROLE_LABELS.get(role, role),
                "product": product,
                "parts": parts,
                "density": density_val,
                "product_density": product_density,
            }
        )

    if missing_density_errors:
        raise ValidationError(
            "Розрахунок неможливий: відсутня густина для "
            + ", ".join(missing_density_errors)
            + ". Задайте густину в довіднику або оберіть інший компонент."
        )

    if not active:
        raise ValidationError("Додайте хоча б один компонент із часткою > 0.")

    base_entry = next((c for c in active if c["role"] == "base"), None)
    if from_base and base_entry is None:
        raise ValidationError("Для режиму «Від основи» потрібен основний продукт із часткою > 0.")

    parts_sum = sum((c["parts"] for c in active), Decimal("0"))
    if parts_sum <= 0:
        raise ValidationError("Сума часток має бути більшою за нуль.")

    for comp in active:
        comp["fraction"] = comp["parts"] / parts_sum

    effective_density = sum((c["fraction"] * c["density"] for c in active), Decimal("0"))
    if effective_density <= 0:
        raise ValidationError("Ефективна густина суміші має бути більшою за нуль.")

    if from_base:
        if norm_mode == "volume":
            base_volume = amount
        else:
            base_volume = amount / base_entry["density"]
        total_volume = base_volume / base_entry["fraction"]
    else:
        if norm_mode == "volume":
            total_volume = amount
        else:
            total_volume = amount / effective_density

    rows = []
    cum_ml = Decimal("0")
    cum_g = Decimal("0")
    total_add_ml = Decimal("0")
    total_add_g = Decimal("0")

    for comp in active:
        g_exact = total_volume * comp["fraction"] * comp["density"]
        if not use_density and norm_mode == "weight":
            ml_exact = g_exact / comp["product_density"]
        else:
            ml_exact = total_volume * comp["fraction"]
        cum_ml += ml_exact
        cum_g += g_exact

        is_poured_base = bool(from_base and comp is base_entry)
        add_ml = Decimal("0") if is_poured_base else ml_exact
        add_g = Decimal("0") if is_poured_base else g_exact
        total_add_ml += add_ml
        total_add_g += add_g

        prod = comp["product"]
        rows.append(
            {
                "role": comp["role"],
                "role_label": comp["role_label"],
                "product_id": prod.pk,
                "code": prod.code,
                "name": prod.name,
                "density_g_cm3": str(_q3(comp["density"])),
                "parts": str(comp["parts"].normalize()) if comp["parts"] == comp["parts"].to_integral() else str(comp["parts"]),
                "share_pct": str(_q1(comp["fraction"] * Decimal("100"))),
                "grams": str(_q1(g_exact)),
                "ml": str(_q1(ml_exact)),
                "add_grams": str(_q1(add_g)),
                "add_ml": str(_q1(add_ml)),
                "cumulative_grams": str(_q1(cum_g)),
                "cumulative_ml": str(_q1(cum_ml)),
                "already_poured": is_poured_base,
            }
        )

    return {
        "mode": norm_mode,
        "from_base": bool(from_base),
        "total_grams": str(_q1(cum_g)),
        "total_ml": str(_q1(cum_ml)),
        "total_add_grams": str(_q1(total_add_g)),
        "total_add_ml": str(_q1(total_add_ml)),
        "effective_density": str(_q3(effective_density)),
        "rows": rows,
    }
