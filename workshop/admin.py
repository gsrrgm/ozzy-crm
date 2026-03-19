from django.contrib import admin
from .models import Client, Car, Order, ServiceJob, JobMaterial
from .selectors import get_order_total_costs

class JobMaterialInline(admin.TabularInline):
    model = JobMaterial
    extra = 0

class ServiceJobInline(admin.StackedInline):
    model = ServiceJob
    extra = 0
    # Використовуємо autocomplete для великих довідників
    autocomplete_fields = ['element_item', 'operation', 'operation_modifier']

@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ('last_name', 'first_name', 'phone')
    search_fields = ('last_name', 'phone')

@admin.register(Car)
class CarAdmin(admin.ModelAdmin):
    list_display = ('license_plate', 'brand', 'model', 'car_class', 'owner')
    search_fields = ('license_plate', 'vin')
    list_filter = ('car_class', 'brand')

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'car', 'status', 'display_total_price', 'created_at')
    list_filter = ('status', 'stage', 'created_at')
    inlines = [ServiceJobInline]
    readonly_fields = ('created_at',)
    
    def display_total_price(self, obj):
        # Використовуємо наш чистий селектор замість @property моделі
        costs = get_order_total_costs(obj)
        return f"{costs['total']} грн"
    display_total_price.short_description = "Загальна сума"

# Реєструємо допоміжні моделі воркшопа без кастомних налаштувань
admin.site.register(ServiceJob)
admin.site.register(JobMaterial)