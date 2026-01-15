from django.contrib import admin
from .models import Material, Category, Brand

# Реєструємо Категорію
@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name']

# Реєструємо Бренд
@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ['name']

# Реєструємо Матеріал
@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ['name', 'brand', 'category', 'price_per_unit', 'unit']
    search_fields = ['name']
    list_filter = ['category', 'brand']