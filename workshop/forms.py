import re
from django.core.exceptions import ValidationError
from django import forms
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Div
from .models import Client, Car, Order, ServiceJob
from directory.models import BodyElement, Location

## Таблиця відповідності кириличних літер їхнім латинським візуальним двійникам
UKR_PLATE_MAP = str.maketrans(
    "АВЕКМНОРСТХІУФЗ",  # Що шукаємо (кирилиця)
    "ABEKMHOPCTXIYFZ"   # На що міняємо (латиниця)
)

class ClientForm(forms.ModelForm):
    class Meta:
        model = Client
        fields = ['first_name', 'last_name', 'phone']
        widgets = {
            'phone': forms.TextInput(attrs={
            'class': 'phone-mask-ua',
            'placeholder': '+38 (0__) ___ __ __',
            'autocomplete': 'off'
        })
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False # Щоб Crispy не створював власну <form>
    
    def clean_phone(self):
        phone = self.cleaned_data.get('phone', '')
        digits = re.sub(r'\D', '', phone)
        
        if len(digits) < 10:
            raise ValidationError(f"Занадто короткий номер. Потрібно 10 цифр, а введено {len(digits)}.")
        
        # Нормалізація
        if len(digits) == 10:
            digits = '38' + digits
        
        if Client.objects.filter(phone=digits).exclude(pk=self.instance.pk).exists():
            raise ValidationError("Цей номер телефону вже закріплений за іншим клієнтом.")
                
        return digits


class CarForm(forms.ModelForm):
    class Meta:
        model = Car
        fields = ['license_plate', 'vin', 'brand', 'model', 'year', 'owner', 'car_class']
        widgets = {
            'license_plate': forms.TextInput(attrs={
                'class': 'plate-mask-ua', # Залишаємо для JS
                'placeholder': 'AA 1111 BB',
                'autocomplete': 'off'
                # ВИДАЛИЛИ oninput, щоб не заважати масці
            }),
            'vin': forms.TextInput(attrs={
                'class': 'vin-mask', # Залишаємо для JS
                'placeholder': '0AA AA000 0 AA 00000',
                'autocomplete': 'off'
            })
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False
        self.helper.disable_csrf = True

    def clean_license_plate(self):
        raw_plate = self.cleaned_data.get('license_plate', '')
        # Прибираємо пробіли для обробки
        plate = raw_plate.replace(" ", "").upper()
        
        # 1. Конвертуємо відомі літери
        plate = plate.translate(UKR_PLATE_MAP)
        
        # 2. Перевірка на "ліві" символи (якщо залишилася кирилиця, якої нема в мапінгу)
        if re.search(r'[А-Яа-яЁё]', plate):
            forbidden = "".join(set(re.findall(r'[А-Яа-яЁё]', plate)))
            raise ValidationError(f"Номер містить недопустимі кириличні літери: {forbidden}. Використовуйте стандартні серії.")

        # 3. Перевірка структури (2 літери, 4 цифри, 2 літери)
        if not re.match(r'^[A-Z]{2}\d{4}[A-Z]{2}$', plate):
            raise ValidationError("Невірний формат. Має бути: 2 літери, 4 цифри, 2 літери (напр. AA 1111 BB).")

        # 4. Перевірка унікальності
        if Car.objects.filter(license_plate=plate).exclude(pk=self.instance.pk).exists():
            raise ValidationError("Авто з таким номером вже є в базі.")
            
        return plate
    

    def clean_vin(self):
        vin = self.cleaned_data.get('vin', '').replace(" ", "").upper()
        
        if not vin:
            return vin

        # 1. Перевірка на кирилицю (найчастіша помилка)
        if re.search(r'[А-Яа-я]', vin):
            raise ValidationError("VIN-код може містити тільки ЛАТИНСЬКІ літери та цифри. Перемкніть розкладку.")

        # 2. Перевірка довжини
        if len(vin) != 17:
            raise ValidationError(f"VIN-код має містити рівно 17 символів. Зараз введено: {len(vin)}.")

        # 3. Перевірка заборонених символів I, O, Q ^[A-HJ-NPR-Z0-9]{13}[0-9]{4}$
        invalid_chars = [c for c in vin if c in 'IOQ']
        if invalid_chars:
            raise ValidationError(f"Символи {', '.join(set(invalid_chars))} заборонені у VIN-кодах (щоб не плутати з 1 та 0).")
        
        # 3. Перевірка структури (2 літери, 4 цифри, 2 літери)
        if not re.match(r'^[A-HJ-NPR-Z0-9]{13}[0-9]{4}$', vin):
            raise ValidationError("Невірний формат. Має бути: останні 4 символи виключно цифрами (напр. 0AA AA000 0 AA 00000).")

        # 4. Унікальність
        if Car.objects.filter(vin=vin).exclude(pk=self.instance.pk).exists():
            raise ValidationError("Авто з таким VIN-кодом вже існує в системі.")
            
        return vin

class OrderForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ['car', 'client', 'description', 'status', 'stage']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False

# ==========================
# 🛠 ФОРМА МАТРИЦІ (Audatex Style)
# ==========================

class ServiceJobMultiForm(forms.Form):
    """
    Чиста форма для вибору деталі. 
    Більше не конфліктує з 'instance', бо не успадковує StyleMixin.
    """
    element_item = forms.ModelChoiceField(
        queryset=BodyElement.objects.all(),
        label="Деталь/Елемент кузова",
        empty_label="--- Оберіть елемент ---"
    )
    element_loc = forms.ModelChoiceField(
        queryset = Location.objects.all(),
        label = "Розташування",
        empty_label = "оберіть розташування"
    )

    def __init__(self, *args, **kwargs):
        # Видаляємо instance про всяк випадок, якщо View його передасть
        kwargs.pop('instance', None)
        super().__init__(*args, **kwargs)
        
        self.helper = FormHelper()
        self.helper.form_tag = False  
        self.helper.layout = Layout(
            Div('element_item', css_class='mb-4 fw-bold text-primary')
        )

# ==========================
# 📝 РЕДАГУВАННЯ ОДНІЄЇ РОБОТИ
# ==========================

class ServiceJobForm(forms.ModelForm):
    class Meta:
        model = ServiceJob
        fields = ['element_item', 'operation', 'operation_modifier', 'price']
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False