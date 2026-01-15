# preset/models.py
from django.db import models
from storage.models import Material

class JobPreset(models.Model):
    name = models.CharField("Назва шаблону", max_length=100)
    
    # НОВЕ ПОЛЕ: Ціна роботи за цим шаблоном
    work_price = models.DecimalField("Ціна роботи", max_digits=10, decimal_places=2, default=0)

    class Meta:
        verbose_name = "Шаблон робіт"
        verbose_name_plural = "Шаблони робіт"

    def __str__(self):
        return f"{self.name} ({self.work_price} грн)"

class PresetItem(models.Model):
    # ... без змін ...
    preset = models.ForeignKey(JobPreset, related_name='items', on_delete=models.CASCADE)
    material = models.ForeignKey(Material, on_delete=models.CASCADE, verbose_name="Матеріал")
    quantity = models.DecimalField("Кількість", max_digits=10, decimal_places=3)

    def __str__(self):
        return f"{self.material.name} ({self.quantity})"