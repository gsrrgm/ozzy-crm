from django import forms
from directory.models import CarClass, OperationModifier, Operation, BodyElement

class PriceMatrixForm(forms.Form):
    operation = forms.ModelChoiceField(
        queryset=Operation.objects.all(), 
        label="Операція",
        widget=forms.Select(attrs={'class': 'admin-select'})
    )
    element = forms.ModelChoiceField(
        queryset=BodyElement.objects.all(), 
        label="Деталь",
        widget=forms.Select(attrs={'class': 'admin-select'})
    )

    def __init__(self, *args, **kwargs):
        # Витягуємо кастомні аргументи, щоб super() не видавав помилку
        initial_prices = kwargs.pop('initial_prices', {})
        op_id = kwargs.pop('op_id', None)
        super().__init__(*args, **kwargs)
    
        car_classes = CarClass.objects.all()
        
        # Вибираємо модифікатори тільки для цієї операції (ManyToMany)
        if op_id:
            modifiers = OperationModifier.objects.filter(operation__id=op_id)
        else:
            modifiers = OperationModifier.objects.none()

        for cc in car_classes:
            for mod in modifiers:
                field_name = f'price_{cc.id}_{mod.id}'
                val = initial_prices.get(field_name)
                
                self.fields[field_name] = forms.DecimalField(
                    max_digits=10, 
                    decimal_places=2, 
                    required=False,
                    initial=val,
                    widget=forms.NumberInput(attrs={'class': 'price-input', 'step': '1000'})
                )