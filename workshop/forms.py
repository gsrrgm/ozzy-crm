from cProfile import label
from django import forms
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Div
from .models import Client, Car, Order, ServiceJob
from directory.models import BodyElement, Location

# ==========================
# 👥 ФОРМИ ОБ'ЄКТІВ (ModelForms)
# ==========================

class ClientForm(forms.ModelForm):
    class Meta:
        model = Client
        fields = ['first_name', 'last_name', 'phone']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False # Щоб Crispy не створював власну <form>

class CarForm(forms.ModelForm):
    class Meta:
        model = Car
        fields = ['license_plate', 'vin', 'brand', 'model', 'year', 'owner', 'car_class']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False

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