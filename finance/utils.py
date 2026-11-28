# finance/utils.py

from finance.models import MatrixPrice

def get_matrix_price(car_class, element_item, operation, operation_modifier=None):
    """Шукає ціну в матриці за параметрами. Повертає 0, якщо не знайдено."""
    price_obj = MatrixPrice.objects.filter(
        car_class=car_class,
        element_item=element_item,
        operation=operation,
        operation_modifier=operation_modifier
    ).first()
    
    return price_obj.price if price_obj else 0