# workshop/domain/price_calculator.py

def calculate_service_price(base_price, modifier_value=None, discount=0):
    """
    Чиста математика. Їй байдуже, звідки прийшли числа.
    """
    total = base_price
    
    # Якщо є модифікатор (наприклад, +20% за складність)
    if modifier_value:
        total += modifier_value
        
    # Застосовуємо знижку
    if discount > 0:
        total -= (total * (discount / 100))
        
    return max(total, 0)