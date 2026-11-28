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
    list_display = ('id', 'name', 'location')
    list_filter = ('location',)
    search_fields = ('name',)

@admin.register(OperationCategory)
class OperationCategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')
    search_fields = ('name',)

@admin.register(Operation)
class OperationAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'category')
    list_filter = ('category',)
    search_fields = ('name',)

@admin.register(OperationModifier)
class OperationModifierAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')
    search_fields = ('name',)