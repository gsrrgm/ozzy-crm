from django.contrib import admin
from .models import Category, Brand, Material

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'parent')
    prepopulated_fields = {'slug': ('name',)}

@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ('name', 'country')

@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ('name', 'article', 'category', 'brand', 'unit')
    search_fields = ('name', 'article')
    list_filter = ('category', 'brand')