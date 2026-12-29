
from django.db import models


class Location(models.Model):
    name = models.CharField("Назва", max_length=50)
    icon = models.CharField("Іконка", max_length=10, blank=True, default="") 

    def __str__(self):
        return f"{self.icon} {self.name}"

    class Meta:
        verbose_name = "Локація"
        verbose_name_plural = "1. Довідник локацій"


class CarClass(models.Model):
    name = models.CharField("Клас авто", max_length=50) 
    descr = models.CharField("Опис класу", max_length=50, blank=True, null=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Клас авто"
        verbose_name_plural = "2. Класи авто"


class BodyElement(models.Model):
    name = models.CharField("Назва деталі", max_length=100, unique=True)
    default_locations = models.ManyToManyField(
        Location,
        blank=True,
        related_name="body_elements",
        verbose_name="Допустимі локації",
    )
    categories = models.ManyToManyField(
        "OperationCategory",
        blank=True,
        related_name="body_elements",
        verbose_name="Категорії робіт",
    )

    class Meta:
        verbose_name = "Деталь кузова"
        verbose_name_plural = "3. Каталог деталей"
        ordering = ["name"]

    def __str__(self):
        return self.name


STANDARD_MODIFIER_NAME = "Стандарт"


class OperationCategory(models.Model):
    name = models.CharField("Категорія роботи", max_length=50)

    class Meta:
        verbose_name = "Категорія робіт"
        verbose_name_plural = "4. Категорії робіт"

    def __str__(self):
        return self.name


class OperationModifier(models.Model):
    name = models.CharField("Назва модифікатора", max_length=50, unique=True)

    @classmethod
    def get_default(cls):
        obj, _ = cls.objects.get_or_create(name=STANDARD_MODIFIER_NAME)
        return obj

    @classmethod
    def for_operation(cls, operation_id):
        """Повертає модифікатори операції, завжди включаючи «Стандарт» першим."""
        default_mod = cls.get_default()
        if not operation_id:
            return [default_mod]
        assigned = list(
            cls.objects.filter(operations__id=operation_id)
            .exclude(pk=default_mod.pk)
            .order_by("name")
        )
        return [default_mod, *assigned]

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Модифікатор"
        verbose_name_plural = "6. Модифікатори"
        ordering = ["name"]


class Operation(models.Model):
    name = models.CharField("Робота", max_length=50)
    category = models.ForeignKey(
        OperationCategory, on_delete=models.CASCADE, related_name="operations"
    )
    default_modifiers = models.ManyToManyField(
        OperationModifier,
        blank=True,
        related_name="operations",
        verbose_name="Допустимі модифікатори",
    )
    body_elements = models.ManyToManyField(
        BodyElement,
        blank=True,
        related_name="operations",
        verbose_name="Доступні деталі",
    )

    def get_modifiers_with_default(self):
        return OperationModifier.for_operation(self.pk)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Операція"
        verbose_name_plural = "5. Операції"


class PaintProduct(models.Model):
    """Лакофарбовий матеріал або компонент (база, лак, ґрунт, затверджувач, розчинник, добавка)."""

    CATEGORY_CHOICES = [
        ("base", "База / Емаль"),
        ("clearcoat", "Лак"),
        ("primer", "Ґрунт / Наповнювач"),
        ("hardener", "Затверджувач"),
        ("reducer", "Розчинник / Розріджувач"),
        ("additive", "Добавка"),
    ]

    code = models.CharField("Код / Артикул", max_length=40, unique=True)
    name = models.CharField("Назва продукту", max_length=150)
    category = models.CharField("Категорія", max_length=20, choices=CATEGORY_CHOICES)
    density_g_cm3 = models.DecimalField(
        "Густина (г/см³)",
        max_digits=6,
        decimal_places=3,
        null=True,
        blank=True,
        help_text="Порожнє значення або 0.000 означає, що густина не задана.",
    )
    is_active = models.BooleanField("Активний", default=True)

    class Meta:
        verbose_name = "ЛФМ продукт"
        verbose_name_plural = "7. ЛФМ продукти"
        ordering = ["category", "code"]

    @property
    def has_valid_density(self) -> bool:
        return self.density_g_cm3 is not None and self.density_g_cm3 > 0

    def save(self, *args, **kwargs):
        if self.density_g_cm3 is not None and self.density_g_cm3 <= 0:
            self.density_g_cm3 = None
        super().save(*args, **kwargs)

    def __str__(self):
        density_txt = f"{self.density_g_cm3} г/см³" if self.has_valid_density else "густина не задана"
        return f"{self.code} — {self.name} ({density_txt})"


class MixingScheme(models.Model):
    """Схема змішування компонентів ЛФМ із числовими об'ємними частками."""

    name = models.CharField("Назва схеми", max_length=150, unique=True)
    base_product = models.ForeignKey(
        PaintProduct,
        on_delete=models.CASCADE,
        related_name="base_mixing_schemes",
        verbose_name="База / Основний продукт",
    )
    hardener = models.ForeignKey(
        PaintProduct,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="hardener_mixing_schemes",
        verbose_name="Затверджувач",
    )
    reducer = models.ForeignKey(
        PaintProduct,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reducer_mixing_schemes",
        verbose_name="Розчинник / Розріджувач",
    )
    additive = models.ForeignKey(
        PaintProduct,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="additive_mixing_schemes",
        verbose_name="Опційна добавка",
    )
    base_parts = models.DecimalField("Частка основи", max_digits=7, decimal_places=2, default=100)
    hardener_parts = models.DecimalField("Частка затверджувача", max_digits=7, decimal_places=2, default=0)
    reducer_parts = models.DecimalField("Частка розчинника", max_digits=7, decimal_places=2, default=0)
    additive_parts = models.DecimalField("Частка добавки", max_digits=7, decimal_places=2, default=0)
    is_active = models.BooleanField("Активна", default=True)
    notes = models.CharField("Примітка", max_length=255, blank=True)

    class Meta:
        verbose_name = "Схема змішування"
        verbose_name_plural = "8. Схеми змішування"
        ordering = ["name"]

    def __str__(self):
        return self.name