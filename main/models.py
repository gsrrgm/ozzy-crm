from django.db import models
from decimal import Decimal
from django.db.models import Sum, F, DecimalField # <--- Обов'язкові імпорти для математики


from storage.models import Material 

class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'В роботі'),
        ('done', 'Виконано'),
        ('paid', 'Оплачено'),
        ('start', 'Створено'),
    ]
    
    client_name = models.CharField("Клієнт", max_length=100)
    car_number = models.CharField("Номер авто", max_length=20)
    status = models.CharField("Статус", max_length=10, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Наряд"
        verbose_name_plural = "Наряди"

    def __str__(self):
        return f"Наряд #{self.pk} - {self.car_number}"

    @property
    def total_work_price(self):
        return sum((job.work_price for job in self.jobs.all()), start=Decimal(0))

    @property
    def total_materials_price(self):
        return sum((job.total_materials_cost for job in self.jobs.all()), start=Decimal(0))

    @property
    def final_price(self):
        # Сума: Робота + Матеріали
        return self.total_work_price + self.total_materials_price


class ServiceJob(models.Model):
    order = models.ForeignKey(Order, related_name='jobs', on_delete=models.CASCADE)
    name = models.CharField("Назва роботи", max_length=100)
    work_price = models.DecimalField("Ціна роботи", max_digits=10, decimal_places=2, default=0)

    class Meta:
        verbose_name = "Робота"
        verbose_name_plural = "Роботи"

    def __str__(self):
        return self.name

    @property
    def total_materials_cost(self):
        total = Decimal(0)
        for usage in self.materials_used.all():
            cost = usage.quantity * usage.material.price_per_unit 
            total += cost
        return total.quantize(Decimal("0.01"))
    

class JobMaterial(models.Model):
    job = models.ForeignKey(ServiceJob, related_name='materials_used', on_delete=models.CASCADE)
    material = models.ForeignKey(Material, on_delete=models.PROTECT, verbose_name="Матеріал")
    quantity = models.DecimalField("Кількість", max_digits=10, decimal_places=3, default=0)

    class Meta:
        verbose_name = "Витрата матеріалу"
        verbose_name_plural = "Витрати матеріалів"
    
    def __str__(self):
        return f"{self.material.name} ({self.quantity})"
    