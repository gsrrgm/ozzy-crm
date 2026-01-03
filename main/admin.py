from django.contrib import admin
from .models import Material, Order, Detail, ResourceUsage

# 1. Налаштування для редагування розхідників всередині деталі
class ResourceUsageInline(admin.TabularInline):
    model = ResourceUsage
    extra = 1  # Кількість порожніх рядків для нових матеріалів
    verbose_name = "Використаний матеріал"
    verbose_name_plural = "Використані матеріали"

# 2. Налаштування для редагування деталей всередині замовлення
class DetailInline(admin.StackedInline):
    model = Detail
    extra = 1
    show_change_link = True # Додає посилання на повне редагування деталі
    verbose_name = "Деталь на фарбування"
    verbose_name_plural = "Деталі на фарбування"

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    # Що ми бачимо у списку всіх замовлень
    list_display = ('id', 'car_number', 'client_name', 'total_order_work', 'total_order_materials', 'final_price', 'created_at')
    # Фільтри справа
    list_filter = ('created_at',)
    # Пошук за номером авто або іменем клієнта
    search_fields = ('car_number', 'client_name')
    # Додаємо можливість створювати деталі прямо в замовленні
    inlines = [DetailInline]

@admin.register(Detail)
class DetailAdmin(admin.ModelAdmin):
    list_display = ('name', 'order', 'work_price', 'total_materials_cost', 'grand_total')
    list_filter = ('order__car_number',)
    # Додаємо можливість вписувати розхідники прямо в деталі
    inlines = [ResourceUsageInline]

# @admin.register(Material)
# class MaterialAdmin(admin.ModelAdmin):
#     list_display = ('name', 'price_per_unit')
#     search_fields = ('name',)

# Це дозволяє бачити кожен запис використання матеріалу окремо (якщо потрібно)
@admin.register(ResourceUsage)
class ResourceUsageAdmin(admin.ModelAdmin):
    list_display = ('detail', 'material', 'quantity')