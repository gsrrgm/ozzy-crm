# workshop/forms/job_forms.py
from django import forms
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Div, HTML

from workshop.models import BodyElement
from .layout import OperationsTreeLayout

class ServiceJobMultiForm(forms.Form):
    element_item = forms.ModelChoiceField(
        queryset=BodyElement.objects.all(),
        label="Деталь авто",
        empty_label="Виберіть деталь..."
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False # Щоб не було подвійної форми в модалці
        
        # Ось тут ми кажемо Crispy, як виглядає саме ЦЯ форма
        self.helper.layout = Layout(
            Div('element_item', css_class="mb-4"),
            HTML('<label class="form-label fw-bold">Роботи та модифікатори:</label>'),
            OperationsTreeLayout(), # Наше дерево
        )