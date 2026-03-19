from django.contrib import admin
from workshop.models import Client, Car, Order, ServiceJob, JobMaterial
from finance.models import MatrixPrice
from directory.models import Location, CarClass, BodyElement, OperationCategory, Operation, OperationModifier

# ==========================================
# 1. СПОЧАТКУ ВИЗНАЧАЄМО КЛАСИ (Inlines та Admins)
# ==========================================

# Інлайн повинен бути оголошений РАНІШЕ, ніж OrderAdmin
class ServiceJobInline(admin.TabularInline):
    model = ServiceJob
    extra = 0
    autocomplete_fields = ['element_item', 'operation'] # Рекомендую додати

class BodyElementAdmin(admin.ModelAdmin):
    list_filter = ('location',)
    search_fields = ('name',)

class OperationAdmin(admin.ModelAdmin):
    list_filter = ('category',)
    search_fields = ('name',)

# class MatrixPriceAdmin(admin.ModelAdmin):
#     list_display = ('car_class', 'element_item', 'operation', 'operation_modifier', 'price')
#     list_filter = ('car_class', 'operation__category')
#     search_fields = ('element_item__name', 'operation__name')
#     # search_fields виправив на lookup через __name, бо це ForeignKey

class ClientAdmin(admin.ModelAdmin):
    search_fields = ('last_name', 'phone')

class CarAdmin(admin.ModelAdmin):
    list_display = ('license_plate', 'brand', 'model', 'owner')
    search_fields = ('license_plate', 'vin')

class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'car', 'status', 'stage', 'created_at', 'final_price_display')
    list_filter = ('status', 'stage')
    inlines = [ServiceJobInline]
    
    def final_price_display(self, obj):
        return f"{obj.final_price} грн"
    final_price_display.short_description = "Загальна сума"

# ==========================================
# 2. РЕЄСТРАЦІЯ В САМОМУ НИЗУ (Це найнадійніший метод)
# ==========================================

# Прості моделі
admin.site.register(Location)
admin.site.register(CarClass)
admin.site.register(OperationCategory)
admin.site.register(OperationModifier)
admin.site.register(ServiceJob)
admin.site.register(JobMaterial)

# Моделі з налаштуваннями (Модель, КласНалаштувань)
admin.site.register(BodyElement, BodyElementAdmin)
admin.site.register(Operation, OperationAdmin)
#admin.site.register(MatrixPrice, MatrixPriceAdmin)
admin.site.register(Client, ClientAdmin)
admin.site.register(Car, CarAdmin)
admin.site.register(Order, OrderAdmin)