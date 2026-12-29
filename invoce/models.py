from decimal import Decimal

from django.conf import settings
from django.db import models
from directory.models import (
    CarClass,
    BodyElement,
    Location,
    Operation,
    OperationModifier,
)  # Імпортуємо тільки необхідне з довідників
from storage.models import Material
from .validators import (
    NO_PLATE_LABEL,
    is_no_plate_value,
    normalize_license_plate,
    normalize_vin,
    validate_license_plate,
    validate_vin,
)


class Client(models.Model):
    first_name = models.CharField("Ім'я", max_length=30)
    last_name = models.CharField("Прізвище", max_length=30)
    phone = models.CharField("Телефон", max_length=30, unique=True)

    class Meta:
        verbose_name = "Клієнт"
        verbose_name_plural = "Клієнти"

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.phone})"


class Car(models.Model):
    license_plate = models.CharField(
        "Держ. номер",
        max_length=15,
        unique=True,
        blank=True,
        null=True,
        validators=[validate_license_plate],
    )
    vin = models.CharField(
        "VIN код",
        max_length=17,
        unique=True,
        blank=True,
        null=True,
        validators=[validate_vin],
    )
    brand = models.CharField("Марка", max_length=50)
    model = models.CharField("Модель", max_length=50)
    year = models.PositiveIntegerField("Рік випуску", blank=True, null=True)
    engine_volume = models.CharField("Об'єм двигуна", max_length=30, blank=True, null=True)
    color = models.CharField("Колір", max_length=30, blank=True, null=True)

    # Зв'язок з класом авто з додатку directory (потрібен для матриці цін)
    car_class = models.ForeignKey(
        CarClass,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoice_cars",
        verbose_name="Клас авто",
    )

    owner = models.ForeignKey(
        Client,
        related_name="cars",
        on_delete=models.SET_NULL,
        null=True,
        verbose_name="Власник",
    )

    class Meta:
        verbose_name = "Автомобіль"
        verbose_name_plural = "Автомобілі"

    @property
    def display_plate(self) -> str:
        return self.license_plate or NO_PLATE_LABEL

    def clean(self):
        super().clean()
        self.vin = normalize_vin(self.vin) or None
        if not self.license_plate or is_no_plate_value(self.license_plate):
            self.license_plate = None
        else:
            self.license_plate = normalize_license_plate(self.license_plate)

        if not self.license_plate and not self.vin:
            from django.core.exceptions import ValidationError

            raise ValidationError(
                {"license_plate": "Вкажіть держномер авто або VIN-код (для авто «БН»)."}
            )

    def __str__(self):
        owner_name = self.owner.last_name if self.owner else "Без власника"
        return f"{self.display_plate} | {self.brand} {self.model} ({owner_name})"


class Order(models.Model):
    # Статуси замовлення
    STATUS_CHOICES = [
        ("pending", "В роботі"),
        ("done", "Виконано"),
        ("paid", "Оплачено"),
        ("canceled", "Скасовано"),
    ]

    # Етапи для Kanban-дошки (зручний текстовий вибір замість поламаного ForeignKey)
    STAGE_CHOICES = [
        ("new", "📥 Прийомка / Дефектовка"),
        ("parts", "📦 Очікування запчастин"),
        ("body", "🔨 Рихтування / Арматурка"),
        ("paint", "🎨 Фарбування"),
        ("assembly", "🧩 Збірка"),
        ("done", "✅ Готово"),
    ]

    client = models.ForeignKey(
        Client, on_delete=models.PROTECT, related_name="orders", verbose_name="Клієнт"
    )
    car = models.ForeignKey(
        Car, on_delete=models.PROTECT, related_name="orders", verbose_name="Автомобіль"
    )

    status = models.CharField(
        "Статус", max_length=10, choices=STATUS_CHOICES, default="pending"
    )
    stage = models.CharField(
        "Етап робіт", max_length=20, choices=STAGE_CHOICES, default="new"
    )

    description = models.TextField("Опис / Скарга", blank=True)
    materials_total = models.DecimalField(
        "Сума матеріалів (грн)", max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Наряд-замовлення"
        verbose_name_plural = "Наряди-замовлення"

    def __str__(self):
        return f"Наряд #{self.pk} [{self.car.display_plate}]"


# А ось окрема модель для збереження робіт, прив'язаних до цього наряду:
class OrderOperation(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="added_jobs",  # Дозволить писати order.added_jobs.all()
        verbose_name="Наряд-замовлення",
    )
    operation = models.ForeignKey(
        Operation, on_delete=models.PROTECT, verbose_name="Операція"
    )
    modifier = models.ForeignKey(
        OperationModifier,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Модифікатор",
    )
    body_element = models.ForeignKey(
        BodyElement, on_delete=models.PROTECT, verbose_name="Деталь кузова"
    )
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name="Локація",
    )
    price = models.PositiveIntegerField("Ціна (грн)", null=True, blank=True)

    def __str__(self):
        mod = f" [{self.modifier.name}]" if self.modifier else ""
        loc = f" ({self.location.name})" if self.location else ""
        return f"{self.operation.name}{mod} — {self.body_element.name}{loc}"

    class Meta:
        verbose_name = "Виконана робота в наряді"
        verbose_name_plural = "Роботи по наряду"


class OrderMaterial(models.Model):
    """Зафіксовані витрати матеріалу зі складу для конкретного наряду."""

    BLOCK_PART = "part"
    BLOCK_GENERAL = "general"
    BLOCK_CHOICES = [
        (BLOCK_PART, "Блок А — по деталях"),
        (BLOCK_GENERAL, "Блок Б — загальні матеріали"),
    ]

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="used_materials",
        verbose_name="Наряд-замовлення",
    )
    block_type = models.CharField(
        "Блок", max_length=16, choices=BLOCK_CHOICES, default=BLOCK_PART
    )
    order_operation = models.ForeignKey(
        OrderOperation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="material_usages",
        verbose_name="Позиція наряду",
    )
    body_element = models.ForeignKey(
        BodyElement,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name="Деталь кузова",
    )
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name="Локація",
    )
    part_label = models.CharField("Назва деталі", max_length=160, blank=True)
    material = models.ForeignKey(
        Material,
        on_delete=models.PROTECT,
        related_name="order_usages",
        verbose_name="Матеріал зі складу",
    )
    material_name = models.CharField("Назва матеріалу", max_length=255)
    unit = models.CharField(
        "Од. вим.", max_length=10, choices=Material.UNIT_CHOICES, default="pcs"
    )
    quantity = models.DecimalField(
        "Кількість", max_digits=10, decimal_places=3, default=Decimal("0.000")
    )
    unit_price = models.DecimalField(
        "Ціна за од. (грн)", max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    line_total = models.DecimalField(
        "Сума (грн)", max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    written_off = models.BooleanField("Списано зі складу", default=False)
    sort_order = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        verbose_name = "Матеріал у наряді"
        verbose_name_plural = "Матеріали по наряду"
        ordering = ["block_type", "sort_order", "id"]

    def __str__(self):
        prefix = f"{self.part_label}: " if self.part_label else ""
        return f"{prefix}{self.material_name} × {self.quantity} {self.get_unit_display()}"


class MaterialCalculationTemplate(models.Model):
    """Збережений шаблон витрат матеріалів (Блок А та Блок Б) для швидкого заповнення нарядів."""

    name = models.CharField("Назва шаблону", max_length=120, unique=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="material_templates",
        verbose_name="Створив",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Шаблон калькулятора матеріалів"
        verbose_name_plural = "Шаблони калькулятора матеріалів"
        ordering = ["name"]

    def __str__(self):
        return self.name


class MaterialTemplateItem(models.Model):
    """Позиція шаблону калькулятора матеріалів."""

    template = models.ForeignKey(
        MaterialCalculationTemplate,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="Шаблон",
    )
    block_type = models.CharField(
        "Блок",
        max_length=16,
        choices=OrderMaterial.BLOCK_CHOICES,
        default=OrderMaterial.BLOCK_PART,
    )
    body_element = models.ForeignKey(
        BodyElement,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Деталь кузова",
    )
    location = models.ForeignKey(
        Location,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Локація",
    )
    material = models.ForeignKey(
        Material,
        on_delete=models.PROTECT,
        related_name="template_items",
        verbose_name="Матеріал",
    )
    quantity = models.DecimalField(
        "Кількість", max_digits=10, decimal_places=3, default=Decimal("0.000")
    )
    sort_order = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        verbose_name = "Позиція шаблону матеріалів"
        verbose_name_plural = "Позиції шаблонів матеріалів"
        ordering = ["block_type", "sort_order", "id"]

    def __str__(self):
        return f"{self.template.name} — {self.material.name} ({self.quantity})"
