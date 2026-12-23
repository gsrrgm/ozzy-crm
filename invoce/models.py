from django.db import models
from directory.models import (
    CarClass,
    BodyElement,
    Location,
    Operation,
    OperationModifier,
)  # Імпортуємо тільки необхідне з довідників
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
