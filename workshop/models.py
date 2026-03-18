from decimal import Decimal
from django.db import models
from django.db.models import Sum, F, DecimalField
from django.db.models.functions import Coalesce


from storage.models import Category, Material 


# ==========================================
# 📚 1. ДОВІДНИКИ (CATALOGS)
# ==========================================

class Location(models.Model):
    name = models.CharField("Назва", max_length=50)
    icon = models.CharField("Іконка", max_length=10, blank=True, default="") 

    def __str__(self):
        return f"{self.icon} {self.name}"

    class Meta:
        verbose_name = "Локація"
        verbose_name_plural = "Довідник локацій"


class CarClass(models.Model):
    name = models.CharField("Клас авто", max_length=50) 
    descr = models.CharField("Опис классу", max_length=50, blank=True, null=True)

    def __str__(self):
        return f"{self.name}"


class BodyElement(models.Model):
    name = models.CharField("Назва деталі", max_length=100)
    location = models.ForeignKey(
        Location,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Розташування",
    )

    class Meta:
        verbose_name = "Деталь кузова"
        verbose_name_plural = "Каталог деталей"
        unique_together = ("name", "location")

    def __str__(self):
        return f"{self.name} ({self.location.name if self.location else '-'})"
    
class OperationCategory(models.Model):
    name = models.CharField("Категорія роботи", max_length=50) # Малярка, Рихтування...

    class Meta:
        verbose_name = "Категорія робіт"
        verbose_name_plural = "Категорії робіт"

    def __str__(self):
        return self.name

class Operation(models.Model):
    name = models.CharField("Робота", max_length=50)
    category = models.ForeignKey(
        OperationCategory, on_delete=models.CASCADE, related_name="operations" 
    )

    def __str__(self):
        return self.name


class OperationModifier(models.Model):
    operation = models.ForeignKey(
        Operation, on_delete=models.CASCADE, related_name="modifiers"
    )
    name = models.CharField("Розширення", max_length=50)

    def __str__(self):
        return f"{self.name}"


# ==================================================
# 💰 2. МАТРИЦЯ ЦІН
# ==================================================

class MatrixPrice(models.Model):
    car_class = models.ForeignKey(CarClass, on_delete=models.CASCADE, verbose_name="Клас авто")
    element_item = models.ForeignKey(BodyElement, on_delete=models.CASCADE, verbose_name="Деталь")
    operation = models.ForeignKey(Operation, on_delete=models.CASCADE, verbose_name="Тип роботи")
    operation_modifier = models.ForeignKey(OperationModifier, on_delete=models.CASCADE, verbose_name="Варіант")
    
    price = models.DecimalField("Ціна за прайсом", max_digits=10, decimal_places=2, default=0)

    class Meta:
        unique_together = ("car_class", "element_item", "operation", "operation_modifier")
        verbose_name = "Ціна в матриці"
        verbose_name_plural = "Матриця цін"

    def __str__(self):
        return f"{self.operation} - {self.price} грн"


# ==========================================
# 👥 3. КЛІЄНТИ ТА АВТОМОБІЛІ
# ==========================================

class Client(models.Model):
    first_name = models.CharField("Ім'я", max_length=30)
    last_name = models.CharField("Прізвище", max_length=30) # Прибрав unique=True, бо однофамільці бувають
    phone = models.CharField("Телефон", max_length=30, unique=True)

    class Meta:
        verbose_name = "Клієнт"
        verbose_name_plural = "Клієнти"

    def __str__(self):
        return f"{self.first_name} {self.last_name}"


class Car(models.Model):
    license_plate = models.CharField("Держ. номер", max_length=15, unique=True)
    vin = models.CharField("VIN код", max_length=17, blank=True, null=True)
    brand = models.CharField("Марка", max_length=50)
    model = models.CharField("Модель", max_length=50)
    year = models.PositiveIntegerField("Рік випуску", blank=True, null=True)
    color = models.CharField("Колір", max_length=30, blank=True, null=True)
    
    car_class = models.ForeignKey(
        CarClass, 
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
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

    def __str__(self):
        return f"{self.license_plate} | {self.brand}"


# ==========================================
# 📋 4. ОСНОВНІ БІЗНЕС-ПРОЦЕСИ (ORDER & JOBS)
# ==========================================

class Order(models.Model):
    STATUS_CHOICES = [
        ("pending", "В роботі"),
        ("done", "Виконано"),
        ("paid", "Оплачено"),
        ("canceled", "Скасовано"),
    ]

    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name="orders", verbose_name="Клієнт", null=True, blank=True)
    car = models.ForeignKey(Car, on_delete=models.PROTECT, related_name="orders", verbose_name="Автомобіль", null=True, blank=True)

    status = models.CharField("Статус", max_length=10, choices=STATUS_CHOICES, default="pending")
    
    # ✅ FIX: related_name англійською. Це поточний етап (напр. "Малярка")
    stage = models.ForeignKey(OperationCategory, on_delete=models.SET_NULL, null=True, related_name='orders', verbose_name="Етап роботи")
    
    description = models.TextField("Опис / Скарга", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Наряд"
        verbose_name_plural = "Наряди"

    def __str__(self):
        return f"Наряд #{self.pk} ({self.car})"

    @property
    def total_work_price(self):
        # ✅ FIX: Тепер це працює, бо в ServiceJob ціна це число (price), а не об'єкт
        return self.jobs.aggregate(total=Coalesce(Sum("price"), Decimal(0)))["total"]

    @property
    def total_materials_price(self):
        # Розрахунок матеріалів
        return JobMaterial.objects.filter(job__order=self).aggregate(
            total=Coalesce(Sum(F("quantity") * F("material__price_per_unit"), output_field=DecimalField()), Decimal(0))
        )["total"]

    # total_parts_price видалив, як ти і просив (окрема сутність)

    @property
    def final_price(self):
        return self.total_work_price + self.total_materials_price


class ServiceJob(models.Model):
    order = models.ForeignKey(Order, related_name="jobs", on_delete=models.CASCADE)
    
    # ✅ FIX: Замінив CharField на ForeignKey
    category = models.ForeignKey(
        OperationCategory, 
        related_name="jobs", 
        on_delete=models.PROTECT,
        verbose_name="Категорія"
    )

    element_item = models.ForeignKey(BodyElement, on_delete=models.PROTECT, verbose_name="Деталь")
    element_loc = models.ForeignKey(Location, on_delete=models.PROTECT, verbose_name="Розташування", null=True, blank=True)
    operation = models.ForeignKey(Operation, on_delete=models.PROTECT, verbose_name="Робота")
    operation_modifier = models.ForeignKey(OperationModifier, on_delete=models.PROTECT, verbose_name="Варіант")
    
    # ✅ FIX: Ціна — це число! Ми копіюємо його з матриці при створенні, 
    # але зберігаємо тут, щоб історія не "попливла".
    price = models.DecimalField("Вартість", max_digits=10, decimal_places=2, default=0)
    
    name = models.CharField("Ручна примітка", max_length=100, blank=True, null=True)

    class Meta:
        verbose_name = "Робота"
        verbose_name_plural = "Роботи"

    def __str__(self):
        return f"{self.operation} - {self.price} грн"




class JobMaterial(models.Model):
    job = models.ForeignKey(
        ServiceJob, 
        related_name="materials_used",  # 👈 Тепер: job.materials_used.all()
        on_delete=models.CASCADE
    )
    material = models.ForeignKey(
        Material, 
        related_name="usages_in_jobs",  # 👈 Тепер: material.usages_in_jobs.all() (історія використання)
        on_delete=models.PROTECT, 
        verbose_name="Матеріал"
    )
    quantity = models.DecimalField("Кількість", max_digits=10, decimal_places=3, default=0)

    class Meta:
        verbose_name = "Витрата матеріалу"
        verbose_name_plural = "Витрати матеріалів"

    def __str__(self):
        return f"{self.material.name} ({self.quantity})"