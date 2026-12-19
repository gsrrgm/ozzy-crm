from django import forms

from .models import Car, OrderOperation
from .validators import normalize_license_plate, validate_license_plate
from directory.models import BodyElement


class CarForm(forms.ModelForm):
    class Meta:
        model = Car
        fields = ["license_plate", "vin", "brand", "model", "year", "color", "car_class", "owner"]

    def clean_license_plate(self):
        raw_plate = self.cleaned_data.get("license_plate", "")
        plate = validate_license_plate(raw_plate)
        if Car.objects.filter(license_plate=plate).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Авто з таким держномером вже є в базі.")
        return normalize_license_plate(plate)


class SelectPartsForm(forms.Form):
    # Приймаємо список ID деталей, які прийшли з чекбоксів
    parts = forms.MultipleChoiceField(required=True, error_messages={'required': 'Оберіть хоча б одну деталь.'})

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Динамічно наповнюємо вибір із бази, щоб Django перевіряв валідність
        self.fields['parts'].choices = [
            (element.pk, element.name) for element in BodyElement.objects.all()
        ]
    

class OrderOperationForm(forms.ModelForm):
    class Meta:
        model = OrderOperation
        fields = ['operation', 'modifier']
        widgets = {
            'operation': forms.Select(attrs={'class': 'form-select'}),
            'modifier': forms.Select(attrs={'class': 'form-select'}),
        }
