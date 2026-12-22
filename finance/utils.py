from decimal import Decimal

from directory.models import OperationModifier
from finance.models import MatrixPrice


def get_matrix_price(car_class, element_item, operation, operation_modifier=None):
    """Шукає ціну в матриці за параметрами (за замовчуванням бере модифікатор «Стандарт»)."""
    if not car_class:
        return Decimal("0")

    default_modifier = OperationModifier.get_default()
    resolved_modifier = operation_modifier or default_modifier

    price_obj = MatrixPrice.objects.filter(
        car_class=car_class,
        element_item=element_item,
        operation=operation,
        operation_modifier=resolved_modifier,
    ).first()

    if price_obj is None and resolved_modifier.pk == default_modifier.pk:
        price_obj = MatrixPrice.objects.filter(
            car_class=car_class,
            element_item=element_item,
            operation=operation,
            operation_modifier__isnull=True,
        ).first()

    return price_obj.price if price_obj else Decimal("0")


def calculate_order_jobs(order):
    """Рахує ціни для всіх робіт наряду та повертає список і загальну суму."""
    jobs = order.added_jobs.select_related(
        "operation", "operation__category", "modifier", "body_element", "location"
    ).all()

    jobs_with_prices = []
    total_sum = Decimal("0")
    car_class = order.car.car_class if order.car else None
    default_modifier = OperationModifier.get_default()

    for job in jobs:
        if job.price is not None:
            price = Decimal(job.price)
        else:
            price = get_matrix_price(
                car_class=car_class,
                element_item=job.body_element,
                operation=job.operation,
                operation_modifier=job.modifier or default_modifier,
            )

        jobs_with_prices.append({"job": job, "price": price})
        total_sum += price

    return jobs_with_prices, total_sum