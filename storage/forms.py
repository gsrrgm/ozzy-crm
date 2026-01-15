# storage/forms.py
from django import forms
from .models import Material  # Модель ТОВАРУ

class MaterialCreateForm(forms.ModelForm):
    class Meta:
        model = Material
        # Поля для створення НОВОГО товару
        fields = ('name', 'article', 'brand', 'price_per_unit', 'unit', 'quantity') 
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'article': forms.TextInput(attrs={'class': 'form-control'}),
            'price_per_unit': forms.NumberInput(attrs={'class': 'form-control'}),
            # і так далі...
            'data-theme': 'bootstrap-5',
        }