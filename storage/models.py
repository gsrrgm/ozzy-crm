from decimal import Decimal, ROUND_HALF_UP

from django.db import models
from django.utils.text import slugify


_UK_TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "h", "ґ": "g", "д": "d", "е": "e",
    "є": "ye", "ж": "zh", "з": "z", "и": "y", "і": "i", "ї": "yi", "й": "y",
    "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r",
    "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch",
    "ш": "sh", "щ": "shch", "ь": "", "ю": "yu", "я": "ya", "ы": "y", "э": "e",
    "ё": "yo", "ъ": "",
}


def _slugify_uk(text: str) -> str:
    lowered = (text or "").strip().lower()
    mapped = "".join(_UK_TRANSLIT.get(ch, ch) for ch in lowered)
    return slugify(mapped) or "category"


def _format_decimal_trim(value) -> str:
    if value is None:
        return "0"
    dec = Decimal(value)
    if dec == 0:
        return "0"
    normalized = dec.normalize()
    text = format(normalized, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


class Category(models.Model):
    name = models.CharField("Назва категорії", max_length=100)
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="children",
        verbose_name="Батьківська категорія",
    )
    slug = models.SlugField(unique=True, blank=True)

    class Meta:
        verbose_name = "Категорія"
        verbose_name_plural = "Категорії"

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = _slugify_uk(self.name)
            candidate = base_slug
            suffix = 2
            while Category.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                candidate = f"{base_slug}-{suffix}"
                suffix += 1
            self.slug = candidate
        super().save(*args, **kwargs)

    @classmethod
    def descendant_ids_for(cls, category_id: int) -> list[int]:
        """Повертає ID самої категорії та всіх її вкладених підкатегорій."""
        all_rows = list(cls.objects.values_list("id", "parent_id"))
        children_map: dict[int | None, list[int]] = {}
        for cid, pid in all_rows:
            children_map.setdefault(pid, []).append(cid)

        result = []
        queue = [category_id]
        seen = set()
        while queue:
            cur = queue.pop(0)
            if cur in seen:
                continue
            seen.add(cur)
            result.append(cur)
            queue.extend(children_map.get(cur, []))
        return result

    def __str__(self):
        return f"{self.parent.name} > {self.name}" if self.parent else self.name


class Brand(models.Model):
    name = models.CharField("Бренд", max_length=100, unique=True)
    country = models.CharField("Країна", max_length=50, blank=True)

    class Meta:
        verbose_name = "Бренд"
        verbose_name_plural = "Бренди"

    def __str__(self):
        return self.name


class Material(models.Model):
    UNIT_CHOICES = [
        ("pcs", "шт"),
        ("l", "л"),
        ("ml", "мл"),
        ("kg", "кг"),
        ("g", "г"),
        ("m", "м"),
    ]

    name = models.CharField("Назва матеріалу", max_length=255)
    article = models.CharField("Артикул", max_length=50, unique=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="materials")
    brand = models.ForeignKey(Brand, on_delete=models.PROTECT, related_name="materials")

    # Залишок з точністю до 3 знаків (наприклад, 0.005 кг)
    quantity = models.DecimalField("Залишок", max_digits=10, decimal_places=3, default=0)
    price_per_unit = models.DecimalField("Ціна за од.", max_digits=10, decimal_places=2, default=0)
    unit = models.CharField("Од. вим.", max_length=10, choices=UNIT_CHOICES, default="pcs")
    min_limit = models.DecimalField("Мін. ліміт", max_digits=10, decimal_places=3, default=0)

    class Meta:
        verbose_name = "Матеріал"
        verbose_name_plural = "Матеріали"

    @property
    def stock_status(self) -> str:
        """Стан залишку: 'out' (немає), 'low' (нижче або рівно мін. ліміту), 'ok'."""
        if self.quantity <= 0:
            return "out"
        if self.min_limit > 0 and self.quantity <= self.min_limit:
            return "low"
        return "ok"

    @property
    def stock_status_label(self) -> str:
        status = self.stock_status
        if status == "out":
            return "Немає"
        if status == "low":
            return "Мін. залишок"
        return "В наявності"

    @property
    def is_low_stock(self) -> bool:
        return self.stock_status in ("low", "out")

    @property
    def total_value(self) -> Decimal:
        return (Decimal(self.quantity) * Decimal(self.price_per_unit)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    @property
    def formatted_quantity(self) -> str:
        return _format_decimal_trim(self.quantity)

    @property
    def formatted_min_limit(self) -> str:
        return _format_decimal_trim(self.min_limit)

    def __str__(self):
        return f"{self.name} ({self.formatted_quantity} {self.get_unit_display()})"


class StorageMixingRecipe(models.Model):
    """Рецепт змішування базового матеріалу складу (лак, ґрунт) із компонентами."""

    RATIO_VOLUME = "volume"
    RATIO_WEIGHT = "weight"
    RATIO_UNIT_CHOICES = [
        (RATIO_VOLUME, "За об'ємом (мл / л)"),
        (RATIO_WEIGHT, "За вагою (г / кг)"),
    ]

    base_material = models.ForeignKey(
        Material,
        on_delete=models.CASCADE,
        related_name="mixing_recipes",
        verbose_name="Базовий матеріал",
    )
    name = models.CharField("Назва схеми / рецепта", max_length=150)
    ratio_unit = models.CharField(
        "Одиниця пропорції",
        max_length=10,
        choices=RATIO_UNIT_CHOICES,
        default=RATIO_VOLUME,
    )
    is_default = models.BooleanField("Активний за замовчуванням", default=False)
    is_active = models.BooleanField("Активний", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Рецепт змішування (склад)"
        verbose_name_plural = "Рецепти змішування (склад)"
        unique_together = ("base_material", "name")
        ordering = ["base_material__name", "-is_default", "name"]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_default:
            StorageMixingRecipe.objects.filter(
                base_material_id=self.base_material_id,
                is_default=True,
            ).exclude(pk=self.pk).update(is_default=False)

    def __str__(self):
        default_mark = " ★" if self.is_default else ""
        return f"{self.base_material.name} — {self.name}{default_mark}"


class StorageMixingRecipeComponent(models.Model):
    """Компонент рецепта змішування зі складу (база, затверджувач, розчинник, добавка)."""

    ROLE_BASE = "base"
    ROLE_HARDENER = "hardener"
    ROLE_REDUCER = "reducer"
    ROLE_ADDITIVE = "additive"
    ROLE_CHOICES = [
        (ROLE_BASE, "База / Основа"),
        (ROLE_HARDENER, "Затверджувач"),
        (ROLE_REDUCER, "Розчинник"),
        (ROLE_ADDITIVE, "Добавка"),
    ]

    recipe = models.ForeignKey(
        StorageMixingRecipe,
        on_delete=models.CASCADE,
        related_name="components",
        verbose_name="Рецепт",
    )
    role = models.CharField(
        "Роль компонента",
        max_length=16,
        choices=ROLE_CHOICES,
        default=ROLE_HARDENER,
    )
    material = models.ForeignKey(
        Material,
        on_delete=models.PROTECT,
        related_name="recipe_components",
        verbose_name="Матеріал складу",
    )
    ratio = models.DecimalField(
        "Коефіцієнт / Частка",
        max_digits=10,
        decimal_places=3,
        default=Decimal("1.000"),
        help_text="Відносна частка або коефіцієнт (напр., 100 : 50 : 10 або 0.500 до 1 бази).",
    )
    sort_order = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        verbose_name = "Компонент рецепта"
        verbose_name_plural = "Компоненти рецептів"
        ordering = ["sort_order", "id"]

    def __str__(self):
        return f"{self.get_role_display()}: {self.material.name} ({_format_decimal_trim(self.ratio)})"
