from django.db import models
from directory.models import CarClass, BodyElement, Operation, OperationModifier

class MatrixPrice(models.Model):
    car_class = models.ForeignKey(CarClass, on_delete=models.CASCADE, verbose_name="Клас авто")
    element_item = models.ForeignKey(BodyElement, on_delete=models.CASCADE, verbose_name="Деталь")
    operation = models.ForeignKey(Operation, on_delete=models.CASCADE, verbose_name="Тип роботи")
    operation_modifier = models.ForeignKey(OperationModifier, on_delete=models.CASCADE, verbose_name="Варіант", null=True, blank=True)
    
    price = models.DecimalField("Ціна за прайсом", max_digits=10, decimal_places=2, default=0)

    class Meta:
        unique_together = ("car_class", "element_item", "operation", "operation_modifier")
        verbose_name = "Ціна в матриці"
        verbose_name_plural = "Матриця цін"

    def clean(self):
        super().clean()
        if self.operation_modifier is None:
            self.operation_modifier = OperationModifier.get_default()

    def __str__(self):
        return f"{self.operation} ({self.car_class}) - {self.price} грн"
    

    