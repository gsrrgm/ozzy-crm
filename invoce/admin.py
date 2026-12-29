from django.contrib import admin

# Register your models here.
# from directory.models import (
#     Location,
#     CarClass,
#     BodyElement,
#     OperationCategory,
#     Operation,
#     OperationModifier
# )
from .models import (
    MaterialCalculationTemplate,
    MaterialTemplateItem,
    Order,
    OrderMaterial,
    OrderOperation,
)

# # 1. Реєстрація довідників
# @admin.register(Location)
# class LocationAdmin(admin.ModelAdmin):
#     list_display = ('id', 'icon', 'name')
#     search_fields = ('name',)

# @admin.register(CarClass)
# class CarClassAdmin(admin.ModelAdmin):
#     list_display = ('id', 'name', 'descr')
#     search_fields = ('name',)

# @admin.register(BodyElement)
# class BodyElementAdmin(admin.ModelAdmin):
#     list_display = ('id', 'name', 'location')
#     list_filter = ('location',)
#     search_fields = ('name',)

# @admin.register(OperationCategory)
# class OperationCategoryAdmin(admin.ModelAdmin):
#     list_display = ('id', 'name')
#     search_fields = ('name',)

# @admin.register(Operation)
# class OperationAdmin(admin.ModelAdmin):
#     list_display = ('id', 'name', 'category')
#     list_filter = ('category',)
#     search_fields = ('name',)

# @admin.register(OperationModifier)
# class OperationModifierAdmin(admin.ModelAdmin):
#     list_display = ('id', 'name')
#     search_fields = ('name',)


# 2. Реєстрація замовлень та доданих до них робіт
@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'client', 'car', 'status', 'stage', 'created_at')
    list_filter = ('status', 'stage')
    search_fields = ('client__name', 'car__license_plate') # Змініть поля залежно від вашої моделі Client/Car якщо потрібно


@admin.register(OrderOperation)
class OrderOperationAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'operation', 'body_element', 'modifier', 'location', 'price')
    list_filter = ('order', 'operation')
    search_fields = ('order__id', 'operation__name')


@admin.register(OrderMaterial)
class OrderMaterialAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'block_type', 'part_label', 'material_name', 'quantity', 'unit_price', 'line_total', 'written_off')
    list_filter = ('block_type', 'unit', 'written_off')
    search_fields = ('order__id', 'material_name', 'part_label')


class MaterialTemplateItemInline(admin.TabularInline):
    model = MaterialTemplateItem
    extra = 1


@admin.register(MaterialCalculationTemplate)
class MaterialCalculationTemplateAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'created_by', 'updated_at')
    search_fields = ('name',)
    inlines = [MaterialTemplateItemInline]