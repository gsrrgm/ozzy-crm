from django import forms
from formset.renderers.bootstrap import FormRenderer
from dal import autocomplete

# ПРИБРАЛИ: from formset.utils import FormMixin <-- Цього більше не треба

from .models import ServiceJob, JobMaterial, Order
from storage.models import Material


# --- ДОДАЙ ЦЕЙ КЛАС (Повертаємо OrderForm) ---
class OrderForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = [
            "client_name",
            "car_number",
            "status",
        ]  # Перевір, чи ці поля у тебе в моделі
        widgets = {
            "auto": forms.TextInput(attrs={"class": "form-control"}),
            "owner": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }


class ServiceJobForm(forms.ModelForm):
    default_renderer = FormRenderer()

    class Meta:
        model = ServiceJob
        fields = ["name", "work_price"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "work_price": forms.NumberInput(attrs={"class": "form-control"}),
        }


class JobMaterialForm(forms.ModelForm):
    class Meta:
        model = JobMaterial
        fields = ('material', 'quantity')
        widgets = {
            'material': autocomplete.ModelSelect2(
                url='storage:material-autocomplete', # Посилаємось на storage
                attrs={
                    'data-placeholder': 'Почніть вводити назву...',
                    'data-minimum-input-length': 0, # 0 = показувати список одразу при кліку
                    'class': 'form-control',
                    'data-theme': 'bootstrap-5'
                }
            ),
            'quantity': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1'}),
        }




