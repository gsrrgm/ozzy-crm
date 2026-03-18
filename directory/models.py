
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
        verbose_name_plural = "3. Каталог деталей"
        unique_together = ("name", "location")

    def __str__(self):
        return f"{self.name} ({self.location.name if self.location else '-'})"


class OperationCategory(models.Model):
    name = models.CharField("Категорія роботи", max_length=50)

    class Meta:
        verbose_name = "Категорія робіт"
        verbose_name_plural = "4. Категорії робіт"

    def __str__(self):
        return self.name


class Operation(models.Model):
    name = models.CharField("Робота", max_length=50)
    category = models.ForeignKey(
        OperationCategory, on_delete=models.CASCADE, related_name="operations" 
    )

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Операція"
        verbose_name_plural = "5. Операції"


class OperationModifier(models.Model):
    operation = models.ForeignKey(
        Operation, on_delete=models.CASCADE, related_name="modifiers"
    )
    name = models.CharField("Розширення", max_length=50)

    def __str__(self):
        return f"{self.name}"

    class Meta:
        verbose_name = "Модифікатор"
        verbose_name_plural = "6. Модифікатори"