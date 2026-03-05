
from asyncio import format_helpers
from django import forms
from workshop.models import Client, Car, Order, ServiceJob, Operation

# --- 🎨 MIXIN ДЛЯ КРАСИ (BOOTSTRAP) ---
class StyleMixin:
    """
    Цей міксін автоматично додає клас 'form-control' до всіх полів.
    Щоб форми в модалці виглядали стильно без зайвого HTML.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            # Додаємо клас Bootstrap
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs['class'] = 'form-check-input'
            else:
                field.widget.attrs['class'] = 'form-control'

# ==========================
# 👥 ФОРМА КЛІЄНТА
# ==========================
class ClientForm(StyleMixin, forms.ModelForm):
    class Meta:
        model = Client
        fields = ['first_name', 'last_name', 'phone']
        widgets = {
            'phone': forms.TextInput(attrs={'placeholder': '+380...'}),
        }

# ==========================
# 🚗 ФОРМА АВТОМОБІЛЯ
# ==========================
class CarForm(StyleMixin, forms.ModelForm):
    class Meta:
        model = Car
        fields = ['license_plate', 'vin', 'brand', 'model', 'year', 'owner', 'car_class']
        widgets = {
            'license_plate': forms.TextInput(attrs={'placeholder': 'АА0000АА'}),
            'year': forms.NumberInput(attrs={'min': 1900, 'max': 2025}),
        }

# ==========================
# 📋 ФОРМА НАРЯДУ (ORDER)
# ==========================
class OrderForm(StyleMixin, forms.ModelForm):
    class Meta:
        model = Order
        fields = ['car', 'client', 'description', 'status', 'stage']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Опис пошкоджень або скарги клієнта'}),
        }
    
    # Можна додати логіку: якщо вибрали авто, клієнт підтягується сам (але це вже JS/HTMX магія на майбутнє)

# ==========================
# 🛠 ФОРМА РОБОТИ (Для додавання в наряд)
# ==========================
# workshop/forms.py
from django.template.loader import render_to_string
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Div, HTML, LayoutObject
from .models import ServiceJob, BodyElement

# ... твої існуючі форми (ClientForm, CarForm тощо) ...
class OperationsTreeLayout(LayoutObject):
    def render(self, form, context, template_pack=None, **kwargs):
        # Ми передаємо весь контекст, щоб шаблон бачив 'operations_tree'
        return render_to_string('workshop/partials/operations_tree.html', context.flatten())

class ServiceJobMultiForm(forms.Form):
    """Форма для масового додавання робіт через дерево"""
    element_item = forms.ModelChoiceField(
        queryset=BodyElement.objects.all(),
        label="Деталь/Елемент авто",
        empty_label="--- Виберіть елемент ---",
        widget=forms.Select(attrs={'class': 'form-select'})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False  # Важливо для універсальної модалки
        
        # Визначаємо структуру форми через Crispy Layout
        self.helper.layout = Layout(
            Div('element_item', css_class="mb-4"),
            HTML('<label class="form-label fw-bold">Оберіть операції:</label>'),
            OperationsTreeLayout(),  # Вставляємо наше дерево
        )

# Якщо тобі ще потрібен ServiceJobForm для РЕДАГУВАННЯ однієї роботи:
class ServiceJobForm(forms.ModelForm):
    class Meta:
        model = ServiceJob
        fields = ['element_item', 'operation', 'operation_modifier', 'price']
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False