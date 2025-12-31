from django import forms
from django.forms import inlineformset_factory
from .models import Order, Detail, ResourceUsage, Material, MaterialPreset, PresetItem

class OrderForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ['client_name', 'car_number']
        labels = {
            'client_name': 'ПІБ Клієнта',
            'car_number': 'Держ. номер авто',
        }
        widgets = {
            'client_name': forms.TextInput(attrs={'placeholder': 'Іванов Іван'}),
            'car_number': forms.TextInput(attrs={'placeholder': 'AA 1234 BB'}),
        }

class DetailForm(forms.ModelForm):
    class Meta:
        model = Detail
        fields = ['name', 'work_price']
        labels = {
            'name': 'Назва роботи або вузла',
            'work_price': 'Ціна за роботу (грн)',
        }

# --- НОВИЙ КЛАС ДЛЯ РЯДКА МАТЕРІАЛІВ ---
class ResourceUsageForm(forms.ModelForm):
    class Meta:
        model = ResourceUsage
        fields = ('material', 'quantity')
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Робимо кількість необов'язковою, щоб форма не видавала помилку
        self.fields['quantity'].required = False
        # Можна також додати placeholder
        self.fields['quantity'].widget.attrs.update({'placeholder': '0.00'})

# Оновлений формсет
ResourceFormSet = inlineformset_factory(
    Detail, 
    ResourceUsage,
    form=ResourceUsageForm,  # Вказуємо нашу кастомну форму
    fields=('material', 'quantity'),
    extra=1,                 # 1 порожнє поле за замовчуванням
    can_delete=True,         # Краще залишити True для гнучкості
    labels={
        'material': 'Оберіть матеріал',
        'quantity': 'Кількість',
    }
)


# ----- ПРЕССЕТИ МАТЕРІАЛІВ -----
class MaterialPresetForm(forms.ModelForm):
    class Meta:
        model = MaterialPreset
        fields = ['name', 'detail_name', 'work_price']
        labels = {
            'name': 'Назва шаблону',
            'detail_name': 'Назва роботи (яка підставиться в деталь)',
            'work_price': 'Ціна роботи (грн)',
        }

PresetItemFormSet = inlineformset_factory(
    MaterialPreset, 
    PresetItem,
    fields=('material', 'quantity'),
    extra=1,
    can_delete=True
)