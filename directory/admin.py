from django.contrib import admin
from .models import (
    Location, CarClass, BodyElement, 
    OperationCategory, Operation, OperationModifier
)

@admin.register(BodyElement)
class BodyElementAdmin(admin.ModelAdmin):
    list_display = ('name', 'location')
    list_filter = ('location',)
    search_fields = ('name',) # Обов'язково для autocomplete

@admin.register(Operation)
class OperationAdmin(admin.ModelAdmin):
    list_display = ('name', 'category')
    list_filter = ('category',)
    search_fields = ('name',) # Обов'язково для autocomplete

@admin.register(OperationModifier)
class OperationModifierAdmin(admin.ModelAdmin):
    list_display = ('name',)
    search_fields = ('name',)

# Прості реєстрації
admin.site.register(Location)
admin.site.register(CarClass)
admin.site.register(OperationCategory)