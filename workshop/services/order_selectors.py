# workshop/selectors.py (або workshop/services/order_selectors.py)

from directory.models import OperationCategory


def get_grouped_order_jobs(order):
    """
    Повертає структуровані дані робіт по категоріях для OrderDetail.
    Це чистий Python-словник, який легко тестувати.
    """
    categories = OperationCategory.objects.all()
    grouped_jobs = []
    
    for cat in categories:
        jobs = order.jobs.filter(category=cat).select_related('operation', 'operation_modifier', 'element_item')
        
        if jobs.exists():
            grouped_jobs.append({
                'category': cat,
                'jobs': jobs,
                'total': sum(job.price for job in jobs)
            })
    return grouped_jobs