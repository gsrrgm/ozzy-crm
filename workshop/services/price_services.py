# workshop/services/price_services.py
from finance.models import MatrixPrice

# workshop/services/price_services.py
def get_operation_price(operation, car_class, element_item, operation_modifier):
    price_entry = MatrixPrice.objects.filter(
        operation=operation,
        car_class=car_class,
        element_item=element_item,
        operation_modifier=operation_modifier
    ).first()
    return price_entry.price if price_entry else 0

# def set_job_price(job):
#     """
#     Встановлює ціну для об'єкта ServiceJob, витягуючи дані з його полів.
#     """
#     if job.price == 0:
#         car_class = job.order.car.car_class if job.order and job.order.car else None
        
#         # 🔥 ОСЬ ТУТ БУЛА ПОМИЛКА. Передаємо всі 4 аргументи:
#         job.price = get_operation_price(
#             operation=job.operation,
#             car_class=car_class,
#             element_item=job.element_item,         # беремо деталь з самої роботи
#             operation_modifier=job.operation_modifier # беремо модифікатор з роботи
#         )
#     return job