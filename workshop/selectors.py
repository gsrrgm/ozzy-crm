# workshop/selectors.py
from .models import Operation

def get_operations_list():
    """Повертає список операцій з підтягнутими модифікаторами"""
    # Використовуємо 'modifiers', бо так вказано в related_name моделі OperationModifier
    return Operation.objects.prefetch_related('modifiers').all().order_by('name')