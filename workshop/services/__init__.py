# workshop/services/__init__.py
from .job_services import create_bulk_jobs_from_tree
from .price_services import set_job_price, get_operation_price
# Потім додаси інші:
# from .price_services import calculate_job_price