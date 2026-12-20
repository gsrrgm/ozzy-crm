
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

    def get_modifiers_with_default(self):
        return OperationModifier.for_operation(self.pk)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Операція"
        verbose_name_plural = "5. Операції"