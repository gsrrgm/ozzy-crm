# workshop/services/job_services.py
from workshop.models import Operation, OperationModifier, ServiceJob
from .price_services import set_job_price

# workshop/services/job_services.py
from workshop.models import ServiceJob


from .price_services import get_operation_price

def create_bulk_jobs_from_tree(order, tree_data, element_item):
    """
    tree_data: список кортежів (operation_id, modifier_id)
    """
    for op_id, mod_id in tree_data:
        op = Operation.objects.get(id=op_id)
        mod = OperationModifier.objects.get(id=mod_id)
        
        # Рахуємо ціну для конкретної пари
        price = get_operation_price(
            operation=op,
            car_class=order.car.car_class,
            element_item=element_item,
            operation_modifier=mod
        )
        
        ServiceJob.objects.create(
            category=op.category,
            order=order,
            operation=op,
            operation_modifier=mod,
            element_item=element_item,
            price=price
        )