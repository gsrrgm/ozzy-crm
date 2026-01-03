from django.db import models



class Category(models.Model):
    name = models.CharField(max_length=100, verbose_name="Назва категорії")
    # Зв'язок на самого себе для підкатегорій
    parent = models.ForeignKey(
        'self', 
        on_delete=models.CASCADE, 
        null=True, 
        blank=True, 
        related_name='children',
        verbose_name="Батьківська категорія"
    )
    slug = models.SlugField(unique=True, blank=True)

    class Meta:
        verbose_name = "Категорія"
        verbose_name_plural = "Категорії"

    def __str__(self):
        return f"{self.parent.name} > {self.name}" if self.parent else self.name

class Brand(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="Бренд/Виробник")
    country = models.CharField(max_length=50, blank=True, verbose_name="Країна")

    class Meta:
        verbose_name = "Бренд"
        verbose_name_plural = "Бренди"

    def __str__(self):
        return self.name

class Material(models.Model):
    name = models.CharField(max_length=255, verbose_name="Назва матеріалу")
    article = models.CharField(max_length=50, unique=True, verbose_name="Артикул/Код")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='materials')
    brand = models.ForeignKey(Brand, on_delete=models.PROTECT, related_name='materials')
    price_per_unit = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=0, 
        verbose_name="Ціна за одиницю"
    )
    unit = models.CharField(
        max_length=10, 
        choices=[('pcs', 'шт'), ('l', 'л'), ('kg', 'кг')], 
        default='pcs',
        verbose_name="Одиниці виміру"
    )
    min_limit = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Мін. залишок")

    class Meta:
        verbose_name = "Матеріал"
        verbose_name_plural = "Матеріали"

    def __str__(self):
        return f"[{self.brand}] {self.name}"