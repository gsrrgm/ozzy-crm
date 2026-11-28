from django import forms
from .models import OrderOperation

class OrderOperationbForm(forms.ModelForm):
    class Meta:
        model = OrderOperation
        fields = ['operation', 'modifier', 'body_element', 'location']
        widgets = {
            'operation': forms.Select(attrs={'class': 'form-select'}),
            'modifier': forms.Select(attrs={'class': 'form-select'}),
            'body_element': forms.Select(attrs={'class': 'form-select'}),
            'location': forms.Select(attrs={'class': 'form-select'}),
        }