from decimal import Decimal
from pyexpat import model
from django.db import models
from django.db.models import Sum, F, DecimalField
from django.db.models.functions import Coalesce

# Імпорт з іншого додатку (перевір, чи він існує)
from storage.models import Material 

# ==========================================
# 👥 1. КЛІЄНТИ ТА АВТОМОБІЛІ
# ==========================================

class Client(models.Model):
    first_name = models.CharField("Ім'я", max_length=30) 
    last_name = models.CharField("Прізвище", max_length=30, unique=True) 
    phone = models.CharField("Телефон", max_length=30, unique=True)
      
    class Meta:
        verbose_name = "Клієнт"
        verbose_name_plural = "Клієнти"

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.phone})"


class Car(models.Model):
    license_plate = models.CharField("Держ. номер", max_length=15, unique=True)
    vin = models.CharField("VIN код", max_length=17, blank=True, null=True)
    brand = models.CharField("Марка", max_length=50)   
    model = models.CharField("Модель", max_length=50) 
    year = models.PositiveIntegerField("Рік випуску", blank=True, null=True)
    color = models.CharField("Колір", max_length=30, blank=True, null=True)
    
    owner = models.ForeignKey(
        Client, 
        related_name='cars', 
        on_delete=models.SET_NULL, 
        null=True, 
        verbose_name="Власник"
    )
    
    class Meta:
        verbose_name = "Автомобіль"
        verbose_name_plural = "Автомобілі"

    def __str__(self):
        owner_name = self.owner.last_name if self.owner else "Немає власника"
        return f"{self.license_plate} | {self.brand} ({owner_name})"


# ==========================================
# 📋 2. ОРДЕР (НАРЯД-ЗАМОВЛЕННЯ)
# ==========================================

class Order(models.Model):
    # Статуси (Життєвий цикл замовлення)
    STATUS_CHOICES = [
        ('pending', 'В роботі'),
        ('done', 'Виконано'),
        ('paid', 'Оплачено'),
        ('canceled', 'Скасовано'),
    ]
    
    # Етапи (Для Kanban-дошки)
    STAGE_CHOICES = [
        ('new', '📥 Прийомка / Дефектовка'),
        ('parts', '📦 Очікування запчастин'),
        ('body', '🔨 Рихтування / Арматурка'),
        ('paint', '🎨 Фарбування'),
        ('assembly', '🧩 Збірка'),
        ('done', '✅ Готово'),
    ]

    # Основні поля
    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name="orders", verbose_name="Клієнт", null=True, blank=True)
    car = models.ForeignKey(Car, on_delete=models.PROTECT, related_name="orders", verbose_name="Автомобіль", null=True, blank=True)
    
    status = models.CharField("Статус", max_length=10, choices=STATUS_CHOICES, default='pending')
    stage = models.CharField("Етап робіт", max_length=20, choices=STAGE_CHOICES, default='new')
    
    description = models.TextField("Опис / Скарга", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Наряд"
        verbose_name_plural = "Наряди"

    def __str__(self):
        car_info = self.car.license_plate if self.car else "Без авто"
        return f"Наряд #{self.pk} - {car_info}"

    # --- Фінансова математика (Properties) ---
    
    @property
    def total_work_price(self):
        """Сума вартості всіх робіт"""
        return self.jobs.aggregate(total=Coalesce(Sum('work_price'), Decimal(0)))['total']

    @property
    def total_materials_price(self):
        """Сума витрачених матеріалів (через роботи)"""
        # Складна агрегація через зв'язки
        return JobMaterial.objects.filter(job__order=self).aggregate(
            total=Coalesce(Sum(F('quantity') * F('material__price_per_unit'), output_field=DecimalField()), Decimal(0))
        )['total']

    @property
    def total_parts_price(self):
        """Сума запчастин"""
        return self.parts.aggregate(
            total=Coalesce(Sum(F('price') * F('quantity'), output_field=DecimalField()), Decimal(0))
        )['total']

    @property
    def final_price(self):
        """ПОВНА СУМА: Роботи + Матеріали + Запчастини"""
        return self.total_work_price + self.total_materials_price + self.total_parts_price


# ==========================================
# 🛠 3. РОБОТИ ТА МАТЕРІАЛИ
# ==========================================

class ServiceJob(models.Model):

    STATUS_CHOICES = [
        ('start', '🔵 почато'),
        ('worked', '🟡 в роботі'),
        ('end', '🟢 зробленно'),
    ]
    
    CATEGORY_CHOICES = [
        ('painting', '🎨 Фарбування'),
        ('bodywork', '🔨 Рихтування'),
        ('assembly', '🔧 Арматурка'),
        ('defect', '🔍 Дефектовка'),
        ('parts', '📦 Запчастини (Legacy)'), # Залишив для сумісності, але краще юзати модель SparePart
    ]  

    order = models.ForeignKey(Order, related_name='jobs', on_delete=models.CASCADE)
    name = models.CharField("Назва роботи", choices=STATUS_CHOICES, max_length=100)
    work_price = models.DecimalField("Ціна роботи", max_digits=10, decimal_places=2, default=0)
    category = models.CharField("Категорія", max_length=20, choices=CATEGORY_CHOICES, default='defect')

    class Meta:
        verbose_name = "Робота"
        verbose_name_plural = "Роботи"

    def __str__(self):
        return f"{self.name} ({self.get_category_display()})"

    @property
    def total_materials_cost(self):
        """Вартість матеріалів тільки для цієї роботи"""
        total = Decimal(0)
        for usage in self.materials_used.all():
            cost = usage.quantity * usage.material.price_per_unit 
            total += cost
        return total.quantize(Decimal("0.01"))
    

# class JobMaterial(models.Model):
#     job = models.ForeignKey(ServiceJob, related_name='materials_used', on_delete=models.CASCADE)
#     material = models.ForeignKey(Material, on_delete=models.PROTECT, verbose_name="Матеріал")
#     quantity = models.DecimalField("Кількість", max_digits=10, decimal_places=3, default=0)

#     class Meta:
#         verbose_name = "Витрата матеріалу"
#         verbose_name_plural = "Витрати матеріалів"
    
#     def __str__(self):
#         return f"{self.material.name} ({self.quantity})"


# ==========================================
# 📦 4. СКЛАД ТА ЗАПЧАСТИНИ
# ==========================================

class SparePart(models.Model):
    STATUS_CHOICES = [
        ('need', '🔴 Треба замовити'),
        ('ordered', '🟡 Замовлено'),
        ('stock', '🟢 На складі (під клієнта)'),
        ('installed', '✅ Встановлено'),
        ('leftover', '🔵 Залишок / Склад'),
    ]
    
    CONDITION_CHOICES = [
        ('new', 'Нова'),
        ('used', 'Б/У'),
    ]

    # Зв'язок з ордером:
    # null=True -> запчастина може лежати на складі "нічия"
    # on_delete=SET_NULL -> якщо видалити ордер, запчастина залишиться на складі
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, related_name='parts', verbose_name="Наряд", null=True, blank=True)
    
    name = models.CharField("Назва запчастини", max_length=200)
    condition = models.CharField("Стан", max_length=10, choices=CONDITION_CHOICES, default='new')
    
    # Фінанси
    price = models.DecimalField("Ціна продажу (Клієнту)", max_digits=10, decimal_places=2, default=0)
    purchase_price = models.DecimalField("Ціна закупівлі", max_digits=10, decimal_places=2, default=0, blank=True, null=True)
    
    quantity = models.IntegerField("Кількість", default=1)
    status = models.CharField("Статус", max_length=20, choices=STATUS_CHOICES, default='need')

    class Meta:
        verbose_name = "Запчастина"
        verbose_name_plural = "Запчастини"

    def __str__(self):
        location = f"Order #{self.order.pk}" if self.order else "СКЛАД"
        return f"{self.name} ({location})"

    @property
    def total_price(self):
        return self.price * self.quantity
    

#================================
# 5. прайс робіт
#===================================

class LaborCatalog(models.Model):
    name = models.CharField("Назва деталі/вузла", max_length=100, unique=True)

    # ---ДЕФЕКТОВКА---
    price_defect = models.DecimalField("Дефектовка", max_digits=10, decimal_places=2, default=0 )

    # --- АРМАТУРКА ---
    price_ri = models.DecimalField("Зняти/Поставити (З/В)", max_digits=10, decimal_places=2, default=0)
    price_da = models.DecimalField("Розібрати/Зібрати (Р/З)", max_digits=10, decimal_places=2, default=0)
    
    # --- МАЛЯРКА ---
    price_paint = models.DecimalField("Фарбування (База)", max_digits=10, decimal_places=2, default=0)
    price_paint_new = models.DecimalField("Фарбування (Нова деталь)", max_digits=10, decimal_places=2, default=0, help_text="Зазвичай дешевше (мокрий по мокрому)")
    price_polish = models.DecimalField("Полірування", max_digits=10, decimal_places=2, default=0)

    # --- РИХТУВАННЯ ---
    # Рихтування важко стандартизувати, але можна додати мінімальну ставку
    price_repair_min = models.DecimalField("Рихтування (Мін.)", max_digits=10, decimal_places=2, default=0)

    class Meta:
        verbose_name = "Норматив (Каталог)"
        verbose_name_plural = "Довідник робіт"
        ordering = ['name']

    def __str__(self):
        return f"{self.name} (Фарб: {self.price_paint}, З/В: {self.price_ri})"    


# from django.db import models
# from decimal import Decimal
# from django.db.models import Sum, F, DecimalField 


# from storage.models import Material 


# class Client(models.Model):
#     first_name = models.CharField("Ім'я", max_length=30) 
#     last_name = models.CharField("Прізвище", max_length=30, unique=True) 
#     phone = models.CharField("Телефон", max_length=30, unique=True)
      

#     class Meta:
#         verbose_name = "Клієнт"
#         verbose_name_plural = "Клієнти"

#     def __str__(self):
#         return f"{self.first_name} {self.last_name} ({self.phone})"


# # 2. АВТОМОБІЛЬ
# class Car(models.Model):
#     license_plate = models.CharField("Держ. номер", max_length=15, unique=True)
#     vin = models.CharField("VIN код", max_length=17, blank=True, null=True)
#     brand = models.CharField("Марка", max_length=50)   
#     model = models.CharField("Модель", max_length=50) 
#     year = models.PositiveIntegerField("Рік випуску", blank=True, null=True)
#     color = models.CharField("Колір", max_length=30, blank=True, null=True)
#     owner = models.ForeignKey(Client, 
#                               related_name='cars', 
#                               on_delete=models.SET_NULL, 
#                               null=True, 
#                               verbose_name="Власник")
    
#     def __str__(self):
#         owner_name = self.owner.last_name if self.owner else "Немає власника"
#         return f"{self.license_plate} | {self.brand} ({owner_name})"

#     class Meta:
#         verbose_name = "Автомобіль"
#         verbose_name_plural = "Автомобілі"


# # 3. ОРДЕР
# # main/models.py

# class Order(models.Model):
#     # 1. СТАТУСИ (Загальні)
#     STATUS_CHOICES = [
#         ('pending', 'В роботі'),
#         ('done', 'Виконано'),
#         ('paid', 'Оплачено'),
#         ('canceled', 'Скасовано'), # Додав, щоб прибирати з дошки
#     ]
    
#     # 2. 🔥 ЕТАПИ (Для Дашборда) - ЦЕ ТЕ, ЧОГО НЕ ВИСТАЧАЛО
#     STAGE_CHOICES = [
#         ('new', '📥 Прийомка / Дефектовка'),
#         ('parts', '📦 Очікування запчастин'),
#         ('body', '🔨 Рихтування / Арматурка'),
#         ('paint', '🎨 Фарбування'),
#         ('assembly', '🧩 Збірка'),
#         ('done', '✅ Готово'),
#     ]

#     # Поля
#     status = models.CharField("Статус", max_length=10, choices=STATUS_CHOICES, default='pending')
    
#     # 🔥 Додаємо поле STAGE
#     stage = models.CharField("Етап робіт", max_length=20, choices=STAGE_CHOICES, default='new')
    
#     created_at = models.DateTimeField(auto_now_add=True)
#     updated_at = models.DateTimeField(auto_now=True)
#     description = models.TextField("Опис", blank=True) # Корисно додати опис

#     # Зв'язки
#     client = models.ForeignKey(
#         Client, 
#         on_delete=models.PROTECT, 
#         related_name="orders",    
#         verbose_name="Клієнт", 
#         null=True, 
#         blank=True
#     )
    
#     car = models.ForeignKey(
#         Car, 
#         on_delete=models.PROTECT, 
#         verbose_name="Автомобіль",
#         related_name="orders",
#         null=True, 
#         blank=True
#     )

#     class Meta:
#         verbose_name = "Наряд"
#         verbose_name_plural = "Наряди"

#     def __str__(self):
#         car_info = self.car.license_plate if self.car else "Без авто"
#         return f"Наряд #{self.pk} - {car_info}"

#     # --- Фінанси ---
#     @property
#     def total_work_price(self):
#         return sum((job.work_price for job in self.jobs.all()), start=Decimal(0))

#     @property
#     def total_materials_price(self):
#         # Тут треба брати або з JobMaterial, або якось інакше. 
#         # Якщо логіка в job.total_materials_cost вірна, то так:
#         return sum((job.total_materials_cost for job in self.jobs.all()), start=Decimal(0))

#     @property
#     def final_price(self):
#         # Робота + Матеріали + Запчастини (з нової моделі)
#         parts_sum = sum((part.total_price for part in self.parts.all()), start=Decimal(0))
#         return self.total_work_price + self.total_materials_price + parts_sum
    






# class ServiceJob(models.Model):

#     CATEGORY_CHOICES = [
#         ('painting', '🎨 Фарбування'),
#         ('bodywork', '🔨 Рихтування'),
#         ('assembly', '🔧 Арматурка'),
#         ('defect', '🔍 Дефектовка'),
#         ('parts', '📦 Запчастини'),
#     ]  


#     order = models.ForeignKey(Order, related_name='jobs', on_delete=models.CASCADE)
#     name = models.CharField("Назва роботи", max_length=100)
#     work_price = models.DecimalField("Ціна роботи", max_digits=10, decimal_places=2, default=0)
#     category = models.CharField(
#         max_length=20, 
#         choices=CATEGORY_CHOICES, 
#         default='defect', # За замовчуванням нехай буде фарбування
#         verbose_name="Категорія"
#     )

#     class Meta:
#         verbose_name = "Робота"
#         verbose_name_plural = "Роботи"

#     def __str__(self):
#         return f"{self.name} ({self.get_category_display()})"

#     @property
#     def total_materials_cost(self):
#         total = Decimal(0)
#         for usage in self.materials_used.all():
#             cost = usage.quantity * usage.material.price_per_unit 
#             total += cost
#         return total.quantize(Decimal("0.01"))
    

# class JobMaterial(models.Model):
#     job = models.ForeignKey(ServiceJob, related_name='materials_used', on_delete=models.CASCADE)
#     material = models.ForeignKey(Material, on_delete=models.PROTECT, verbose_name="Матеріал")
#     quantity = models.DecimalField("Кількість", max_digits=10, decimal_places=3, default=0)

#     class Meta:
#         verbose_name = "Витрата матеріалу"
#         verbose_name_plural = "Витрати матеріалів"
    
#     def __str__(self):
#         return f"{self.material.name} ({self.quantity})"
    



# class SparePart(models.Model):
#     STATUS_CHOICES = [
#         ('need', '🔴 Треба замовити'),
#         ('ordered', '🟡 Замовлено'),
#         ('stock', '🟢 На складі'),
#         ('installed', '✅ Встановлено'),
#     ]

#     order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='parts', verbose_name="Наряд")
#     name = models.CharField("Назва запчастини", max_length=200)
    
#     # Фінанси
#     price = models.DecimalField("Ціна продажу (Клієнту)", max_digits=10, decimal_places=2, default=0)
#     purchase_price = models.DecimalField("Ціна закупівлі", max_digits=10, decimal_places=2, default=0, blank=True, null=True)
    
#     quantity = models.IntegerField("Кількість", default=1)
#     status = models.CharField("Статус", max_length=20, choices=STATUS_CHOICES, default='need')

#     class Meta:
#         verbose_name = "Запчастина"
#         verbose_name_plural = "Запчастини"

#     def __str__(self):
#         return f"{self.name} ({self.get_status_display()})"

#     # Корисна властивість для шаблону (щоб не рахувати в HTML)
#     @property
#     def total_price(self):
#         return self.price * self.quantity
    