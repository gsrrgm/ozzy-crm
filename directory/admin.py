from django.contrib import admin
from .models import (
    Location, CarClass, BodyElement, 
    OperationCategory, Operation, OperationModifier,
    PaintProduct, MixingScheme,
)

@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ('id', 'icon', 'name')
    search_fields = ('name',)

@admin.register(CarClass)
class CarClassAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'descr')
    search_fields = ('name',)

@admin.register(BodyElement)
class BodyElementAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'get_default_locations', 'get_categories')
    list_filter = ('default_locations', 'categories')
    search_fields = ('name',)
    filter_horizontal = ('default_locations', 'categories')

    @admin.display(description="Допустимі локації")
    def get_default_locations(self, obj):
        return ", ".join(loc.name for loc in obj.default_locations.all()) or "-"

    @admin.display(description="Категорії робіт")
    def get_categories(self, obj):
        return ", ".join(cat.name for cat in obj.categories.all()) or "-"


class BodyElementCategoryInline(admin.TabularInline):
    model = BodyElement.categories.through
    autocomplete_fields = ('bodyelement',)
    extra = 1
    verbose_name = "Пов'язана деталь"
    verbose_name_plural = "Пов'язані деталі"


@admin.register(OperationCategory)
class OperationCategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'get_body_elements_count')
    search_fields = ('name',)
    inlines = [BodyElementCategoryInline]

    @admin.display(description="Кількість деталей")
    def get_body_elements_count(self, obj):
        return obj.body_elements.count()

@admin.register(Operation)
class OperationAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'category', 'get_default_modifiers')
    list_filter = ('category', 'default_modifiers')
    search_fields = ('name',)
    filter_horizontal = ('default_modifiers',)

    @admin.display(description="Допустимі модифікатори")
    def get_default_modifiers(self, obj):
        return ", ".join(mod.name for mod in obj.default_modifiers.all()) or "-"

@admin.register(OperationModifier)
class OperationModifierAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')
    search_fields = ('name',)


@admin.register(PaintProduct)
class PaintProductAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'category', 'density_g_cm3', 'is_active')
    list_filter = ('category', 'is_active')
    search_fields = ('code', 'name')


@admin.register(MixingScheme)
class MixingSchemeAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'base_product', 'base_parts',
        'hardener', 'hardener_parts',
        'reducer', 'reducer_parts',
        'additive', 'additive_parts',
        'is_active',
    )
    list_filter = ('is_active',)
    search_fields = ('name', 'base_product__code', 'base_product__name')