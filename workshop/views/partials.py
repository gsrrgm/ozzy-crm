from django.shortcuts import render

from workshop.forms import ServiceJobMultiForm
from workshop.selectors import get_modifiers_for_operation


def load_modifiers(request):
    """Контролер, який відповідає тільки за відображення шматочка HTML"""
    operation_id = request.GET.get('operation')
    modifiers = get_modifiers_for_operation(operation_id)
    
    form = ServiceJobMultiForm()
    form.fields['operation_modifier'].queryset = modifiers
    
    return render(request, 'workshop/partials/modifier_field.html', {'form': form})