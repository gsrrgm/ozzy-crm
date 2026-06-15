from pyclbr import Class
from django import forms
from directory.models import BodyElement, Location, Operation, OperationModifier
from sandbox.models import Item
from workshop.models import Order, ServiceJob
from django.core.exceptions import ValidationError
from crispy_forms.helper import FormHelper


# --- ФОРМА ЗАПЧАСТИН ---
class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = ['name']
        labels = {'name': ''}

    def clean_name(self):
        name = self.cleaned_data.get('name').strip().capitalize()
        if Item.objects.filter(name=name).exists():
            raise forms.ValidationError("Така запчастина вже є у списку!")
        return name
    
class OneCiForm(forms.Form):
    element_item = forms.ModelChoiceField(
        queryset=BodyElement.objects.all(),
        label="Деталь",
        empty_label="--- Оберіть елемент ---"
    )
    element_loc = forms.ModelChoiceField(
        queryset=Location.objects.all(),
        label="Розташування",
        required=False,
        empty_label="--- Оберіть сторону ---"
    )
    operation = forms.ModelChoiceField(
        queryset=Operation.objects.all(),
        label="Operations",
        empty_label="Select operation"
    )
    operation_modifier = forms.ModelChoiceField(
        queryset=OperationModifier.objects.all(),
        label="Modifiers",
        required=False,
        empty_label="Select modifier"
    )


# --- ФОРМА МАТРИЦІ AUDATEX ---

class SandboxAudatexForm(forms.Form):
    element_item = forms.ModelChoiceField(
        queryset=BodyElement.objects.all(),
        label="Деталь",
        empty_label="--- Оберіть елемент ---"
    )
    element_loc = forms.ModelChoiceField(
        queryset=Location.objects.all(),
        label="Розташування",
        required=False,
        empty_label="--- Оберіть сторону ---"
    )
    # Це поле буде приховане, ми будемо використовувати його name для чекбоксів
    selected_jobs = forms.ModelMultipleChoiceField(
        queryset=Operation.objects.all(),
        required=False,
        widget=forms.MultipleHiddenInput() # Приховуємо стандартний вивід
    )

    def __init__(self, *args, **kwargs):
        # 1. ВИЛОВЛЮЄМО наш кастомний аргумент
        # .pop('full_page', False) видаляє його з kwargs і повертає значення
        full_page = kwargs.pop('full_page', False) 
        
        # 2. ТЕПЕР викликаємо стандартний ініт (вже без зайвого аргументу)
        super().__init__(*args, **kwargs)
        
        # 3. НАЛАШТОВУЄМО FormHelper
        self.helper = FormHelper()
        self.helper.form_tag = False

    def clean(self):
        cleaned_data = super().clean()
        element = cleaned_data.get('element_item')
        location = cleaned_data.get('element_loc')
        jobs = cleaned_data.get('selected_jobs')

        if element and jobs:
            # Отримуємо замовлення
            order = Order.objects.last() 
            
            # Шукаємо роботи, які ВЖЕ є в базі для цієї деталі
            existing_jobs = ServiceJob.objects.filter(
                order=order,
                element_item=element,
                element_loc=location,
                operation__in=jobs
            ).select_related('operation')

            if existing_jobs.exists():
                # Складаємо список назв дублікатів для виводу помилки
                names = ", ".join([j.operation.name for j in existing_jobs])
                raise ValidationError(
                    f"Ці роботи вже додані для цієї деталі: {names}. "
                    "Зніміть з них галочки, щоб зберегти інші."
                )
        return cleaned_data