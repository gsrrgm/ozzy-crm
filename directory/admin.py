from django.contrib import admin
from .models import (
    Location, CarClass, BodyElement, 
    OperationCategory, Operation, OperationModifier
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
    list_display = ('id', 'name', 'get_default_locations')
    list_filter = ('default_locations',)
    search_fields = ('name',)
    filter_horizontal = ('default_locations',)

    @admin.display(description="Допустимі локації")
    def get_default_locations(self, obj):
        return ", ".join(loc.name for loc in obj.default_locations.all()) or "-"

@admin.register(OperationCategory)
class OperationCategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')
    search_fields = ('name',)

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