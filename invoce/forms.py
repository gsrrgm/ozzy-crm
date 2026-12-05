from django import forms

from .models import OrderOperation
from directory.models import BodyElement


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
