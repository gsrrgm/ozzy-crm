from django.contrib import admin
from .models import Client, Car, LaborCatalog, Order, ServiceJob, SparePart
from django import forms



# ==========================================
# 🧱 INLINES (Вбудовані блоки)
# ==========================================

class CarInline(admin.TabularInline):
    """Показує список авто всередині картки Клієнта"""
    model = Car
    extra = 0
    show_change_link = True

# class JobMaterialInline(admin.TabularInline):
#     """Показує матеріали всередині картки Роботи"""
#     model = JobMaterial
#     extra = 1
#     autocomplete_fields = ['material'] # Щоб не гортати список з 1000 матеріалів

class ServiceJobInline(admin.StackedInline):
    """
    Показує роботи всередині Наряду.
    StackedInline займає більше місця, але зручніше для редагування деталей.
    """
    model = ServiceJob
    extra = 0
    show_change_link = True # Додає кнопку "Редагувати" (щоб додати матеріали)

class SparePartInline(admin.TabularInline):
    """Показує запчастини всередині Наряду"""
    model = SparePart
    extra = 0
    fields = ['name', 'status', 'quantity', 'price', 'total_price_display']
    readonly_fields = ['total_price_display']

    def total_price_display(self, obj):
        return f"{obj.total_price} грн"
    total_price_display.short_description = "Сума"


# ==========================================
# 👥 КЛІЄНТИ ТА АВТО
# ==========================================

@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ['last_name', 'first_name', 'phone', 'cars_count']
    search_fields = ['last_name', 'first_name', 'phone']
    inlines = [CarInline]

    def cars_count(self, obj):
        return obj.cars.count()
    cars_count.short_description = "Автомобілів"

@admin.register(Car)
class CarAdmin(admin.ModelAdmin):
    list_display = ['license_plate', 'brand', 'model', 'year', 'owner_link']
    list_filter = ['brand']
    search_fields = ['license_plate', 'vin', 'owner__last_name']
    autocomplete_fields = ['owner']

    def owner_link(self, obj):
        return obj.owner
    owner_link.short_description = "Власник"


# ==========================================
# 📋 НАРЯДИ (ORDERS)
# ==========================================

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'car', 'stage', 'status', 'created_at', 'total_price_display']
    list_filter = ['status', 'stage', 'created_at']
    search_fields = ['id', 'car__license_plate', 'client__last_name']
    autocomplete_fields = ['car', 'client']
    
    # 🔥 Головна фішка: всередині ордера одразу видно роботи і запчастини
    inlines = [ServiceJobInline, SparePartInline]
    
    # Робимо гарний вигляд
    fieldsets = (
        ('Основне', {
            'fields': ('client', 'car', 'description')
        }),
        ('Статус виконання', {
            'fields': ('stage', 'status')
        }),
    )

    def total_price_display(self, obj):
        return f"{obj.final_price} грн"
    total_price_display.short_description = "До сплати"


# ==========================================
# 🛠 РОБОТИ ТА ЗАПЧАСТИНИ
# ==========================================

@admin.register(ServiceJob)
class ServiceJobAdmin(admin.ModelAdmin):
    """Окрема адмінка для робіт, щоб зручно додавати матеріали"""
    list_display = ['name', 'category', 'order', 'work_price', 'materials_cost_display']
    list_filter = ['category']
    search_fields = ['name', 'order__id']
    # inlines = [JobMaterialInline] # Тут додаємо матеріали

    def materials_cost_display(self, obj):
        return f"{obj.total_materials_cost} грн"
    materials_cost_display.short_description = "Матеріали"


@admin.register(SparePart)
class SparePartAdmin(admin.ModelAdmin):
    """
    Адмінка Складу. 
    Дозволяє бачити і ті деталі, що в ремонті, і ті, що просто лежать.
    """
    list_display = ['name', 'status', 'condition', 'quantity', 'price', 'location_display']
    list_filter = ['status', 'condition', ('order', admin.EmptyFieldListFilter)] # Фільтр: На складі / В роботі
    search_fields = ['name']
    
    def location_display(self, obj):
        if obj.order:
            return f"Наряд #{obj.order.id}"
        return "🟢 НА СКЛАДІ"
    location_display.short_description = "Місцезнаходження"

    

# ==========================================
#    ЦІНА  РОБОТИ 
# ==========================================


# 1. Створюємо форму спеціально для Адмінки
class LaborCatalogAdminForm(forms.ModelForm):
    # Додаємо випадаючий список, якого немає в моделі
    VARIANT_CHOICES = [
        ('none', '--- Не генерувати (Тільки цей запис) ---'),
        ('4_sides', '🚗 4 Сторони (Пер.Лів, Пер.Прав, Зад.Лів, Зад.Прав)'),
        ('2_sides', '↔️ Ліва / Права'),
        ('2_pos',   '↕️ Перед / Зад'),
    ]
    
    generate_variants = forms.ChoiceField(
        choices=VARIANT_CHOICES, 
        required=False, 
        label="⚡ АВТО-ГЕНЕРАЦІЯ",
        help_text="Оберіть опцію, щоб автоматично створити копії для різних сторін (ціни скопіюються)."
    )

    class Meta:
        model = LaborCatalog
        fields = '__all__'


@admin.register(LaborCatalog)
class LaborCatalogAdmin(admin.ModelAdmin):
    form = LaborCatalogAdminForm # Підключаємо нашу форму
    
    list_display = ['name', 'price_ri', 'price_da', 'price_paint', 'price_defect']
    search_fields = ['name']
    list_editable = ['price_ri', 'price_da', 'price_paint', 'price_defect']
    
    # Перевизначаємо метод збереження
    def save_model(self, request, obj, form, change):
        generator = form.cleaned_data.get('generate_variants')
        
        # Якщо обрали генерацію - запускаємо магію
        if generator and generator != 'none':
            base_name = obj.name
            variants = []

            # Визначаємо суфікси залежно від вибору
            if generator == '4_sides':
                variants = ["Передні Ліві", "Передні Праві", "Задні Ліві", "Задні Праві"]
            elif generator == '2_sides':
                variants = ["Ліві", "Праві"] # Або "Ліве/Праве" залежно від роду, тут треба універсально
            elif generator == '2_pos':
                variants = ["Передній", "Задній"]

            # Створюємо клони
            for suffix in variants:
                # Формуємо назву: "Двері" + " " + "Передні Ліві"
                # Можна погратися з закінченнями, але поки просто додаємо через пробіл
                new_name = f"{base_name} {suffix}"
                
                # Перевіряємо, чи такий запис вже є, щоб не дублювати
                if not LaborCatalog.objects.filter(name=new_name).exists():
                    LaborCatalog.objects.create(
                        name=new_name,
                        price_ri=obj.price_ri,
                        price_da=obj.price_da,
                        price_paint=obj.price_paint,
                        price_paint_new=obj.price_paint_new,
                        price_polish=obj.price_polish,
                        price_repair_min=obj.price_repair_min
                    )
            
            # Повідомлення адміну
            self.message_user(request, f"✅ Успішно згенеровано {len(variants)} варіантів для '{base_name}'!")
            
            # Питання: чи зберігати САМ шаблон ("Двері")? 
            # Зазвичай ні, бо в прайсі має бути конкретика. 
            # Але якщо хочеш залишити і шаблон - просто видали 'return' нижче.
            return # Не зберігаємо сам шаблон "Двері", тільки варіанти.

        # Якщо генерація не обрана - просто зберігаємо як є
        super().save_model(request, obj, form, change)

# from django.contrib import admin
# from .models import Client, Car, Order

# # 1. Створюємо вбудований блок для Машин
# class CarInline(admin.TabularInline):
#     model = Car
#     extra = 1 # Скільки пустих рядків показувати для нових машин
#     fields = ['license_plate', 'brand', 'model', 'vin'] # Які поля показувати

# # 2. Додаємо цей блок у Клієнта
# @admin.register(Client)
# class ClientAdmin(admin.ModelAdmin):
#     list_display = ['last_name', 'first_name', 'phone']
#     search_fields = ['last_name', 'phone']
#     inlines = [CarInline] # <--- 🔥 ТУТ МАГІЯ

# # 3. Реєструємо Машини окремо (теж корисно)
# @admin.register(Car)
# class CarAdmin(admin.ModelAdmin):
#     list_display = ['license_plate', 'brand', 'owner'] # Додали owner у список
#     list_filter = ['brand']
#     search_fields = ['license_plate', 'owner__last_name'] # Пошук по власнику
#     autocomplete_fields = ['owner'] # Зручний пошук власника, якщо їх багато

# @admin.register(Order)
# class OrderAdmin(admin.ModelAdmin):
#     # list_display = ['id', 'status', 'car', 'client']