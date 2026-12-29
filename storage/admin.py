from django.contrib import admin
from .models import (
    Brand,
    Category,
    Material,
    StorageMixingRecipe,
    StorageMixingRecipeComponent,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "parent", "slug"]
    list_filter = ["parent"]
    search_fields = ["name", "slug"]
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ["name", "country"]
    search_fields = ["name", "country"]


@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = [
        "article",
        "name",
        "brand",
        "category",
        "quantity",
        "unit",
        "min_limit",
        "price_per_unit",
    ]
    list_select_related = ["brand", "category"]
    search_fields = ["name", "article", "brand__name"]
    list_filter = ["category", "brand", "unit"]


class StorageMixingRecipeComponentInline(admin.TabularInline):
    model = StorageMixingRecipeComponent
    autocomplete_fields = ["material"]
    extra = 2
    fields = ("role", "material", "ratio", "sort_order")


@admin.register(StorageMixingRecipe)
class StorageMixingRecipeAdmin(admin.ModelAdmin):
    list_display = ["name", "base_material", "ratio_unit", "is_default", "is_active"]
    list_filter = ["ratio_unit", "is_default", "is_active"]
    list_select_related = ["base_material"]
    search_fields = ["name", "base_material__name", "base_material__article"]
    autocomplete_fields = ["base_material"]
    inlines = [StorageMixingRecipeComponentInline]
