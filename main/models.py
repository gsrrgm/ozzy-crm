from django.db import models
from storage.models import Material

# class Material(models.Model):
#     name = models.CharField(max_length=100)
#     price_per_unit = models.DecimalField(max_digits=10, decimal_places=2)

#     def __str__(self):
#         return self.name

class Order(models.Model):
    client_name = models.CharField(max_length=100)
    car_number = models.CharField(max_length=20)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def pure_work_price(self):
        """Повертає суму роботи без вартості матеріалів"""
        return float(self.total_order_work) - float(self.total_order_materials)

    @property
    def total_order_work(self):
        return sum(d.work_price for d in self.details.all())

    @property
    def total_order_materials(self):
        return sum(d.total_materials_cost for d in self.details.all())

    @property
    def final_price(self):
        return float(self.total_order_work) + self.total_order_materials

class Detail(models.Model):
    order = models.ForeignKey(Order, related_name='details', on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    work_price = models.DecimalField(max_digits=10, decimal_places=2)

    @property
    def total_materials_cost(self):
    # Зверніть увагу на .consumables — це має збігатися з related_name у ResourceUsage
        total = sum(res.quantity * float(res.material.price_per_unit) for res in self.consumables.all())
        return round(total, 2)

    @property
    def grand_total(self):
        return float(self.work_price) + self.total_materials_cost

class ResourceUsage(models.Model):
    detail = models.ForeignKey(Detail, related_name='consumables', on_delete=models.CASCADE)
    material = models.ForeignKey(Material, on_delete=models.PROTECT)
    quantity = models.FloatField()


# пресетси материал
class MaterialPreset(models.Model):
    name = models.CharField(max_length=100, verbose_name="Назва пресета (напр. Лакування крила)")
    detail_name = models.CharField(max_length=255, blank=True, null=True, verbose_name="Назва роботи")
    work_price = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Ціна за роботу")

    def __str__(self):
        return self.name

class PresetItem(models.Model):
    preset = models.ForeignKey(MaterialPreset, on_delete=models.CASCADE, related_name='items')
    material = models.ForeignKey(Material, on_delete=models.CASCADE)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Стандартна кількість")