from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, DecimalField, ExpressionWrapper, F, ProtectedError, Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views import View
from django.views.decorators.http import require_POST

from .forms import BrandForm, CategoryForm, MaterialForm
from .models import Brand, Category, Material


def _build_storage_summary() -> dict:
    """Обчислює загальні показники складу по всій базі матеріалів."""
    agg = Material.objects.aggregate(
        total_value=Sum(
            ExpressionWrapper(
                F("quantity") * F("price_per_unit"),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            )
        ),
    )
    total_count = Material.objects.count()
    out_of_stock_count = Material.objects.filter(quantity__lte=0).count()
    low_stock_count = Material.objects.filter(
        quantity__gt=0,
        min_limit__gt=0,
        quantity__lte=F("min_limit"),
    ).count()
    in_stock_count = total_count - out_of_stock_count - low_stock_count
    total_val = (agg["total_value"] or Decimal("0.00")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return {
        "total_count": total_count,
        "in_stock_count": in_stock_count,
        "low_stock_count": low_stock_count,
        "out_of_stock_count": out_of_stock_count,
        "alert_count": low_stock_count + out_of_stock_count,
        "total_value": f"{total_val:.2f}",
    }


def _serialize_material(material: Material) -> dict:
    return {
        "id": material.pk,
        "name": material.name,
        "article": material.article,
        "category_id": material.category_id,
        "category_name": str(material.category),
        "brand_id": material.brand_id,
        "brand_name": material.brand.name,
        "unit": material.unit,
        "unit_display": material.get_unit_display(),
        "quantity": str(material.quantity),
        "formatted_quantity": material.formatted_quantity,
        "min_limit": str(material.min_limit),
        "formatted_min_limit": material.formatted_min_limit,
        "price_per_unit": f"{material.price_per_unit:.2f}",
        "total_value": f"{material.total_value:.2f}",
        "stock_status": material.stock_status,
        "stock_status_label": material.stock_status_label,
    }


def _parse_payload(request) -> dict:
    content_type = request.content_type or ""
    if "application/json" in content_type:
        try:
            data = json.loads(request.body or "{}")
            return data if isinstance(data, dict) else {}
        except (json.JSONDecodeError, TypeError):
            return {}
    return request.POST.dict()


def _format_form_errors(form) -> str:
    parts = []
    for field, errs in form.errors.items():
        if field == "__all__":
            parts.extend(str(e) for e in errs)
        else:
            label = form.fields[field].label if field in form.fields else field
            parts.append(f"{label}: {', '.join(str(e) for e in errs)}")
    return "; ".join(parts) or "Перевірте коректність заповнення полів."


def _build_ordered_categories():
    """Повертає дерево категорій із сумарною кількістю товарів (з урахуванням підкатегорій)."""
    categories = list(
        Category.objects.select_related("parent")
        .annotate(direct_count=Count("materials"))
        .order_by("name")
    )
    children_by_parent: dict[int | None, list[Category]] = {}
    for cat in categories:
        children_by_parent.setdefault(cat.parent_id, []).append(cat)

    def _subtree_count(cat_obj: Category) -> int:
        total = cat_obj.direct_count
        for child in children_by_parent.get(cat_obj.pk, []):
            total += _subtree_count(child)
        return total

    ordered = []

    def _walk(parent_id: int | None, depth: int):
        for cat in children_by_parent.get(parent_id, []):
            cat.depth = depth
            cat.recursive_count = _subtree_count(cat)
            ordered.append(cat)
            _walk(cat.pk, depth + 1)

    _walk(None, 0)
    return ordered


@login_required
def material_list(request):
    """Головна сторінка складу матеріалів з категоріями, фільтрами та керуванням залишками."""
    q = (request.GET.get("q") or "").strip()
    raw_category = (request.GET.get("category") or "").strip()
    raw_brand = (request.GET.get("brand") or "").strip()
    stock_filter = (request.GET.get("stock") or "").strip()
    sort_key = (request.GET.get("sort") or "name").strip()

    qs = Material.objects.select_related("category", "category__parent", "brand").all()

    if q:
        qs = qs.filter(
            Q(name__icontains=q)
            | Q(article__icontains=q)
            | Q(brand__name__icontains=q)
            | Q(category__name__icontains=q)
        )

    selected_category_id = ""
    if raw_category:
        cat_obj = None
        if raw_category.isdigit():
            cat_obj = Category.objects.filter(pk=int(raw_category)).first()
        else:
            cat_obj = Category.objects.filter(slug=raw_category).first()
        if cat_obj:
            selected_category_id = str(cat_obj.pk)
            descendant_ids = Category.descendant_ids_for(cat_obj.pk)
            qs = qs.filter(category_id__in=descendant_ids)

    selected_brand_id = ""
    if raw_brand and raw_brand.isdigit():
        selected_brand_id = raw_brand
        qs = qs.filter(brand_id=int(raw_brand))

    if stock_filter == "out":
        qs = qs.filter(quantity__lte=0)
    elif stock_filter == "low":
        qs = qs.filter(quantity__gt=0, min_limit__gt=0, quantity__lte=F("min_limit"))
    elif stock_filter == "alert":
        qs = qs.filter(Q(quantity__lte=0) | Q(min_limit__gt=0, quantity__lte=F("min_limit")))
    elif stock_filter == "ok":
        qs = qs.filter(quantity__gt=0).filter(Q(min_limit__lte=0) | Q(quantity__gt=F("min_limit")))
    else:
        stock_filter = ""

    sort_map = {
        "name": ("name", "article"),
        "qty_asc": ("quantity", "name"),
        "qty_desc": ("-quantity", "name"),
        "price_desc": ("-price_per_unit", "name"),
        "price_asc": ("price_per_unit", "name"),
        "article": ("article", "name"),
    }
    if sort_key not in sort_map:
        sort_key = "name"
    qs = qs.order_by(*sort_map[sort_key])

    categories = _build_ordered_categories()
    brands = Brand.objects.annotate(material_count=Count("materials")).order_by("name")
    summary = _build_storage_summary()
    materials = list(qs)

    context = {
        "materials": materials,
        "categories": categories,
        "brands": brands,
        "summary": summary,
        "q": q,
        "selected_category": selected_category_id,
        "selected_brand": selected_brand_id,
        "stock_filter": stock_filter,
        "sort_key": sort_key,
        "has_active_filters": bool(q or selected_category_id or selected_brand_id or stock_filter or sort_key != "name"),
        "material_form": MaterialForm(),
        "category_form": CategoryForm(),
        "brand_form": BrandForm(),
        "unit_choices": Material.UNIT_CHOICES,
    }
    return render(request, "storage/material_list.html", context)


@require_POST
def api_adjust_stock(request, pk: int):
    """Швидка зміна залишку матеріалу (+/- або пряме встановлення кількості)."""
    if not request.user.is_authenticated:
        return JsonResponse({"status": "error", "error": "Потрібна авторизація"}, status=401)

    payload = _parse_payload(request)
    has_delta = "delta" in payload and payload["delta"] not in (None, "")
    has_quantity = "quantity" in payload and payload["quantity"] not in (None, "")
    if not has_delta and not has_quantity:
        return JsonResponse({"status": "error", "error": "Вкажіть зміну або нову кількість."}, status=400)

    try:
        with transaction.atomic():
            material = get_object_or_404(
                Material.objects.select_for_update().select_related("category", "category__parent", "brand"),
                pk=pk,
            )
            if has_delta:
                delta = Decimal(str(payload["delta"]).replace(",", "."))
                new_qty = material.quantity + delta
                if new_qty < 0:
                    new_qty = Decimal("0.000")
            else:
                new_qty = Decimal(str(payload["quantity"]).replace(",", "."))
                if new_qty < 0:
                    return JsonResponse(
                        {"status": "error", "error": "Залишок не може бути від'ємним."},
                        status=400,
                    )

            material.quantity = new_qty.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
            material.save(update_fields=["quantity"])
    except (InvalidOperation, TypeError, ValueError):
        return JsonResponse({"status": "error", "error": "Некоректне числове значення кількості."}, status=400)

    return JsonResponse(
        {
            "status": "success",
            "material": _serialize_material(material),
            "summary": _build_storage_summary(),
        }
    )


@require_POST
def api_save_material(request, pk: int | None = None):
    """Створення або оновлення матеріалу зі сторінки складу."""
    if not request.user.is_authenticated:
        return JsonResponse({"status": "error", "error": "Потрібна авторизація"}, status=401)

    instance = get_object_or_404(Material, pk=pk) if pk is not None else None
    payload = _parse_payload(request)
    form = MaterialForm(payload, instance=instance)
    if not form.is_valid():
        return JsonResponse(
            {
                "status": "error",
                "error": _format_form_errors(form),
                "errors": form.errors,
            },
            status=400,
        )

    material = form.save()
    material = Material.objects.select_related("category", "category__parent", "brand").get(pk=material.pk)
    return JsonResponse(
        {
            "status": "success",
            "material": _serialize_material(material),
            "summary": _build_storage_summary(),
        }
    )


@require_POST
def api_delete_material(request, pk: int):
    """Видалення матеріалу зі складу (із захистом від видалення прив'язаних позицій)."""
    if not request.user.is_authenticated:
        return JsonResponse({"status": "error", "error": "Потрібна авторизація"}, status=401)

    material = get_object_or_404(Material, pk=pk)
    try:
        material.delete()
    except ProtectedError:
        return JsonResponse(
            {
                "status": "error",
                "error": "Неможливо видалити матеріал, оскільки він використовується в роботах або пресетах.",
            },
            status=409,
        )

    return JsonResponse({"status": "success", "summary": _build_storage_summary()})


@require_POST
def api_create_category(request):
    """Швидке створення категорії матеріалів."""
    if not request.user.is_authenticated:
        return JsonResponse({"status": "error", "error": "Потрібна авторизація"}, status=401)

    payload = _parse_payload(request)
    form = CategoryForm(payload)
    if not form.is_valid():
        return JsonResponse(
            {"status": "error", "error": _format_form_errors(form)},
            status=400,
        )

    category = form.save()
    return JsonResponse(
        {
            "status": "success",
            "category": {
                "id": category.pk,
                "name": category.name,
                "label": str(category),
                "parent_id": category.parent_id,
            },
        }
    )


@require_POST
def api_create_brand(request):
    """Швидке створення бренду матеріалів."""
    if not request.user.is_authenticated:
        return JsonResponse({"status": "error", "error": "Потрібна авторизація"}, status=401)

    payload = _parse_payload(request)
    form = BrandForm(payload)
    if not form.is_valid():
        return JsonResponse(
            {"status": "error", "error": _format_form_errors(form)},
            status=400,
        )

    brand = form.save()
    return JsonResponse(
        {
            "status": "success",
            "brand": {
                "id": brand.pk,
                "name": brand.name,
                "country": brand.country,
            },
        }
    )


class MaterialAutocomplete(View):
    """Легкий Select2 JSON endpoint без зовнішньої залежності django-autocomplete-light."""

    def get(self, request):
        if not request.user.is_authenticated:
            return JsonResponse({"results": [], "pagination": {"more": False}}, status=401)

        q = (request.GET.get("q") or "").strip()
        qs = Material.objects.select_related("brand", "category").order_by("name")
        if q:
            qs = qs.filter(
                Q(name__icontains=q)
                | Q(article__icontains=q)
                | Q(brand__name__icontains=q)
            )
        results = [
            {"id": m.pk, "text": f"{m.brand.name} {m.name} ({m.article})"}
            for m in qs[:30]
        ]
        return JsonResponse({"results": results, "pagination": {"more": False}})


@login_required
def search_materials(request):
    """HTMX-пошук матеріалів для зворотньої сумісності з partials."""
    q = (request.GET.get("q") or "").strip()
    materials = Material.objects.select_related("brand", "category")
    if q:
        materials = materials.filter(
            Q(name__icontains=q) | Q(article__icontains=q) | Q(brand__name__icontains=q)
        )
    else:
        materials = materials.none()
    return render(request, "storage/partials/search_results.html", {"materials": materials[:20]})


@login_required
def get_material_row(request, pk: int):
    """Повертає partial-рядок матеріалу за ID."""
    material = get_object_or_404(Material.objects.select_related("brand", "category"), pk=pk)
    return render(
        request,
        "storage/partials/material_row.html",
        {"material": material, "index": request.GET.get("index", 0), "quantity": Decimal("1.00")},
    )
