from django import forms
from .models import Client, Car, Order, ServiceJob, SparePart
from storage.models import Material 

# ==========================================
# 👥 КЛІЄНТИ ТА АВТО
# ==========================================

class ClientForm(forms.ModelForm):
    class Meta:
        model = Client
        fields = ['first_name', 'last_name', 'phone']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': "Ім'я"}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Прізвище'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+380...'}),
        }
        labels = {
            'first_name': "Ім'я",
            'last_name': 'Прізвище',
            'phone': 'Телефон',
        }


class CarForm(forms.ModelForm):
    class Meta:
        model = Car
        fields = ['license_plate', 'brand', 'model', 'vin', 'year', 'color']
        widgets = {
            'license_plate': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'АА0000АА'}),
            'brand': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'BMW'}),
            'model': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'X5'}),
            'vin': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'VIN код'}),
            'year': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '2020'}),
            'color': forms.TextInput(attrs={'class': 'form-control', 'type': 'color', 'style': 'height: 38px;'}), # Колорпікер
        }


# ==========================================
# 📋 НАРЯДИ (ORDERS)
# ==========================================

class OrderForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ['car', 'description', 'status', 'stage']
        widgets = {
            'car': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Опис поломки...'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'stage': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        # Дозволяємо передати клієнта, щоб відфільтрувати список авто тільки цього клієнта
        client = kwargs.pop('client', None)
        super().__init__(*args, **kwargs)
        
        if client:
            self.fields['car'].queryset = Car.objects.filter(owner=client)
            self.fields['car'].empty_label = "Оберіть авто зі списку"


# ==========================================
# 🛠 РОБОТИ (JOBS)
# ==========================================

class ServiceJobForm(forms.ModelForm):
    class Meta:
        model = ServiceJob
        fields = ['category', 'name', 'work_price']
        widgets = {
            'category': forms.Select(attrs={'class': 'form-select'}),
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Назва роботи (напр. Фарбування капота)'}),
            'work_price': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '0.00'}),
        }
        labels = {
            'category': 'Категорія',
            'name': 'Що робимо?',
            'work_price': 'Ціна роботи (грн)',
        }


# ==========================================
# 🎨 МАТЕРІАЛИ (MATERIALS)
# ==========================================

# class JobMaterialForm(forms.ModelForm):
#     class Meta:
#         model = JobMaterial
#         fields = ['material', 'quantity']
#         widgets = {
#             'material': forms.Select(attrs={'class': 'form-select select2'}), # select2 для пошуку (якщо підключиш JS)
#             'quantity': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
#         }


# ==========================================
# 📦 ЗАПЧАСТИНИ (PARTS & WAREHOUSE)
# ==========================================

class SparePartForm(forms.ModelForm):
    class Meta:
        model = SparePart
        # Додали нові поля: condition (стан) та purchase_price (закупка)
        fields = ['name', 'status', 'condition', 'quantity', 'price', 'purchase_price']
        
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Назва запчастини'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'condition': forms.Select(attrs={'class': 'form-select'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control', 'value': 1}),
            'price': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Ціна клієнту'}),
            'purchase_price': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Ціна закупівлі'}),
        }
        labels = {
            'name': 'Назва',
            'status': 'Статус',
            'condition': 'Стан',
            'quantity': 'К-сть',
            'price': 'Продаж (грн)',
            'purchase_price': 'Закупка (грн)'
        }


# from xml.dom import ValidationErr
# from django import forms
# from formset.renderers.bootstrap import FormRenderer
# from dal import autocomplete

# from django.utils.safestring import mark_safe # 👈 Це дозволяє HTML-теги в помилках
# from django.urls import reverse


# from .models import ServiceJob, JobMaterial, Order, Car, Client


# # 1. Форма для Клієнта
# class ClientForm(forms.ModelForm):
#     class Meta:
#         model = Client
#         fields = ["last_name", "first_name", "phone"]
#         widgets = {
#             "last_name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Прізвище"}),
#             "first_name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Ім'я"}),
#             "phone": forms.TextInput(attrs={"class": "form-control", "placeholder": "Телефон"}),
#         }
        

# # 2. Форма для Авто
# class CarForm(forms.ModelForm):
#     class Meta:
#         model = Car
#         fields = ["license_plate", "vin", "brand", "model", "year", "color"]
#         widgets = {
#             "license_plate": forms.TextInput(attrs={"class": "form-control", "placeholder": "АА0000АА"}),
#             "vin": forms.TextInput(attrs={"class": "form-control"}),
#             "brand": forms.TextInput(attrs={"class": "form-control"}), # Або Select, якщо у тебе ForeignKey
#             "model": forms.TextInput(attrs={"class": "form-control"}),
#             "year": forms.NumberInput(attrs={"class": "form-control"}),
#             "color": forms.TextInput(attrs={"class": "form-control"}),
#         }

#     def clean_phone(self):

#         phone = self.cleaned_data.get('phone')

#         # 1. Чистка номера (лишаємо тільки цифри)
#         clean_phone = re.sub(r'[^\d]', '', phone) 
        
#         # Якщо пусто - повертаємо як є (це перехопить required=True)
#         if not clean_phone:
#             return phone

#         # 2. Додаємо +38, якщо треба
#         if clean_phone.startswith('0'):
#             clean_phone = f"+38{clean_phone}"
#         elif clean_phone.startswith('380'):
#             clean_phone = f"+{clean_phone}"
        
#         # 3. Перевірка на дублікат з "розумним" посиланням
#         # exclude(pk=self.instance.pk) дозволяє редагувати самого себе
#         existing_clients = Client.objects.filter(phone=clean_phone).exclude(pk=self.instance.pk)
        
#         if existing_clients.exists():
#             client = existing_clients.first()
#             # Генеруємо посилання на деталі цього клієнта
#             # Перевір, чи правильно вказано ім'я url: 'main:client_detail'
#             client_url = reverse('main:client_detail', args=[client.pk])
            
#             error_message = mark_safe(
#                 f'Клієнт з таким телефоном вже існує! '
#                 f'<a href="{client_url}" class="alert-link" target="_blank">Перейти до {client.last_name} {client.first_name}</a>'
#             )
#             raise ValidationErr(error_message)

#         return clean_phone



# class OrderForm(forms.ModelForm):
#     # 1. Налаштовуємо поле car окремо, щоб дати йому красивий віджет
#     car = forms.ModelChoiceField(
#         queryset=Car.objects.none(), # По замовчуванню пустий (заповнимо в __init__)
#         widget=forms.Select(attrs={'class': 'form-select'}),
#         label="Автомобіль",
#         empty_label="-- Оберіть авто --"
#     )

#     class Meta:
#         model = Order
#         fields = ['car', 'status'] # Поля, які будуть у формі
        
#         # 2. Стилізація для Bootstrap
#         widgets = {
#             'status': forms.Select(attrs={'class': 'form-select'}),
#             'description': forms.Textarea(attrs={
#                 'class': 'form-control', 
#                 'rows': 3, 
            
#             }),
#         }
#         labels = {
#             'status': 'Статус замовлення'
            
#         }

#     # 3. Головна логіка фільтрації
#     def __init__(self, *args, **kwargs):
#         # Витягуємо клієнта, якщо його передали з views.py
#         client = kwargs.pop('client', None)
        
#         super(OrderForm, self).__init__(*args, **kwargs)

#         if client:
#             # СЦЕНАРІЙ 1: Ми на сторінці конкретного клієнта
#             # Показуємо ТІЛЬКИ його машини
#             self.fields['car'].queryset = Car.objects.filter(owner=client)
#             self.fields['car'].empty_label = "-- Оберіть авто цього клієнта --"
#         else:
#             # СЦЕНАРІЙ 2: Ми створюємо ордер через загальне меню
#             # Показуємо ВСІ машини, які є в базі
#             self.fields['car'].queryset = Car.objects.none()
#             self.fields['car'].empty_label = "-- Оберіть будь-яке авто з бази --"


# class ServiceJobForm(forms.ModelForm):
#     default_renderer = FormRenderer()

#     class Meta:
#         model = ServiceJob
#         fields = ['category', "name", "work_price"]
#         widgets = {
#             "category": forms.Select(attrs={'class': 'form-select'}),
#             "name": forms.TextInput(attrs={"class": "form-control"}),
#             "work_price": forms.NumberInput(attrs={"class": "form-control"}),
#         }
#         labels = {
#             'category': 'Категорія',
#             'name': 'Що робити?',
#             'work_price': 'Вартість (грн)'
#         }


# class JobMaterialForm(forms.ModelForm):
#     class Meta:
#         model = JobMaterial
#         fields = ('material', 'quantity')
#         widgets = {
#             'material': autocomplete.ModelSelect2(
#                 url='storage:material-autocomplete', # Посилаємось на storage
#                 attrs={
#                     'data-placeholder': 'Почніть вводити назву...',
#                     'data-minimum-input-length': 0, # 0 = показувати список одразу при кліку
#                     'class': 'form-control',
#                     'data-theme': 'bootstrap-5'
#                 }
#             ),
#             'quantity': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1'}),
#         }



# # main/forms.py
# from .models import SparePart # Не забудь імпортувати

# class SparePartForm(forms.ModelForm):
#     class Meta:
#         model = SparePart
#         fields = ['name', 'status', 'quantity', 'price', 'purchase_price']
        
#         widgets = {
#             'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Назва запчастини'}),
#             'status': forms.Select(attrs={'class': 'form-select'}),
#             'quantity': forms.NumberInput(attrs={'class': 'form-control', 'value': 1}),
#             'price': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Ціна для клієнта'}),
#             'purchase_price': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Закупка (не обов\'язково)'}),
#         }
#         labels = {
#             'name': 'Назва',
#             'status': 'Статус',
#             'quantity': 'Кількість (шт)',
#             'price': 'Ціна продажу (грн)',
#             'purchase_price': 'Ціна закупівлі (грн)'
#         }
