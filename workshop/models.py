from decimal import Decimal
from django.db import models
from django.db.models import Sum, F, DecimalField
from django.db.models.functions import Coalesce

# Імпорти з інших аппів
from directory.models import Location, CarClass, BodyElement, OperationCategory, Operation, OperationModifier
from storage.models import Material 

class Client(models.Model):
    first_name = models.CharField("Ім'я", max_length=30)
    last_name = models.CharField("Прізвище", max_length=30)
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
    
    car_class = models.ForeignKey(CarClass, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Клас авто")
    owner = models.ForeignKey(Client, related_name="cars", on_delete=models.SET_NULL, null=True, verbose_name="Власник")

    class Meta:
        verbose_name = "Автомобіль"
        verbose_name_plural = "Автомобілі"

    def __str__(self):
        return f"{self.license_plate} | {self.brand}"


class Order(models.Model):
    STATUS_CHOICES = [("pending", "В роботі"), ("done", "Виконано"), ("paid", "Оплачено"), ("canceled", "Скасовано")]

    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name="orders", verbose_name="Клієнт", null=True)
    car = models.ForeignKey(Car, on_delete=models.PROTECT, related_name="orders", verbose_name="Автомобіль", null=True)
    status = models.CharField("Статус", max_length=10, choices=STATUS_CHOICES, default="pending")
    stage = models.ForeignKey(OperationCategory, on_delete=models.SET_NULL, null=True, related_name='orders', verbose_name="Етап роботи")
    
    description = models.TextField("Опис / Скарга", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def total_work_price(self):
        return self.jobs.aggregate(total=Coalesce(Sum("price"), Decimal(0)))["total"]

    @property
    def total_materials_price(self):
        return JobMaterial.objects.filter(job__order=self).aggregate(
            total=Coalesce(Sum(F("quantity") * F("material__price_per_unit"), output_field=DecimalField()), Decimal(0))
        )["total"]

    def __str__(self):
        return f"Наряд #{self.pk} ({self.car})"


class ServiceJob(models.Model):
    order = models.ForeignKey(Order, related_name="jobs", on_delete=models.CASCADE)
    category = models.ForeignKey(OperationCategory, on_delete=models.PROTECT, verbose_name="Категорія")
    element_item = models.ForeignKey(BodyElement, on_delete=models.PROTECT, verbose_name="Деталь")
    element_loc = models.ForeignKey(Location, on_delete=models.PROTECT, verbose_name="Розташування", null=True, blank=True)
    operation = models.ForeignKey(Operation, on_delete=models.PROTECT, verbose_name="Робота")
    operation_modifier = models.ForeignKey(OperationModifier, on_delete=models.PROTECT, verbose_name="Варіант", null=True, blank=True)
    
    price = models.DecimalField("Вартість", max_digits=10, decimal_places=2, default=0)
    name = models.CharField("Ручна примітка", max_length=100, blank=True, null=True)

    def __str__(self):
        return f"{self.operation} ({self.element_item})"


class JobMaterial(models.Model):
    job = models.ForeignKey(ServiceJob, related_name="materials_used", on_delete=models.CASCADE)
    material = models.ForeignKey(Material, on_delete=models.PROTECT, verbose_name="Матеріал")
    quantity = models.DecimalField("Кількість", max_digits=10, decimal_places=3, default=0)