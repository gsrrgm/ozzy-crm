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


# finance/utils.py (або де у тебе лежать утиліти)
from .utils import get_matrix_price  # якщо функція в тому ж файлі


def calculate_order_jobs(order):
    """Рахує ціни для всіх робіт наряду та повертає список і загальну суму"""
    jobs = order.added_jobs.select_related("operation", "modifier", "body_element", "location").all()

    jobs_with_prices = []
    total_sum = 0

    for job in jobs:
        car_class = order.car.car_class
        price = get_matrix_price(
            car_class=car_class,
            element_item=job.body_element,
            operation=job.operation,
            operation_modifier=job.modifier,
        )

        jobs_with_prices.append({"job": job, "price": price})
        total_sum += price

    return jobs_with_prices, total_sum