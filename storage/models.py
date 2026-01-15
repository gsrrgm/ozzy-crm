from django.db import models

class Category(models.Model):
    name = models.CharField("Назва категорії", max_length=100)
    parent = models.ForeignKey(
        'self', on_delete=models.CASCADE, null=True, blank=True, 
        related_name='children', verbose_name="Батьківська категорія"
    )
    slug = models.SlugField(unique=True, blank=True)

    class Meta:
        verbose_name = "Категорія"
        verbose_name_plural = "Категорії"

    def __str__(self):
        return f"{self.parent.name} > {self.name}" if self.parent else self.name

class Brand(models.Model):
    name = models.CharField("Бренд", max_length=100, unique=True)
    country = models.CharField("Країна", max_length=50, blank=True)

    class Meta:
        verbose_name = "Бренд"
        verbose_name_plural = "Бренди"

    def __str__(self):
        return self.name

class Material(models.Model):
    UNIT_CHOICES = [
        ('pcs', 'шт'), ('l', 'л'), ('ml', 'мл'), 
        ('kg', 'кг'), ('g', 'г'), ('m', 'м')
    ]

    name = models.CharField("Назва матеріалу", max_length=255)
    article = models.CharField("Артикул", max_length=50, unique=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='materials')
    brand = models.ForeignKey(Brand, on_delete=models.PROTECT, related_name='materials')
    
    # Залишок з точністю до 3 знаків (наприклад, 0.005 кг)
    quantity = models.DecimalField("Залишок", max_digits=10, decimal_places=3, default=0)
    price_per_unit = models.DecimalField("Ціна за од.", max_digits=10, decimal_places=2, default=0)
    unit = models.CharField("Од. вим.", max_length=10, choices=UNIT_CHOICES, default='pcs')
    min_limit = models.DecimalField("Мін. ліміт", max_digits=10, decimal_places=3, default=0)

    class Meta:
        verbose_name = "Матеріал"
        verbose_name_plural = "Матеріали"

    def __str__(self):
        return f"{self.name} ({self.quantity} {self.get_unit_display()})"