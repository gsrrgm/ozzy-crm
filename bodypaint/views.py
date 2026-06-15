import json
from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q

from directory.models import BodyElement, Operation
from workshop.models import Order, ServiceJob
from workshop.services.price_services import get_operation_price

# --- 1. СПИСОК НАРЯДІВ ---

@login_required
def order_list_paint(request):
    """
    Список авто, де статус 'pending' (що в моделі означає 'В роботі') 
    і є хоча б одна малярна робота.
    """
    # ВИПРАВЛЕНО: статус 'pending' замість 'in_progress'
    orders = Order.objects.filter(status='pending').annotate(
        paint_jobs_count=Count(
            'jobs', 
            filter=Q(jobs__category__name='Малярні роботи')
        ),
        pending_approval_count=Count(
            'jobs', 
            filter=Q(jobs__category__name='Малярні роботи', jobs__is_approved=False)
        )
    ).filter(paint_jobs_count__gt=0).select_related('car') # Додано select_related для швидкості

    return render(request, 'bodypaint/order_list.html', {'orders': orders})


# --- 2. ДЕТАЛІЗАЦІЯ НАРЯДУ ДЛЯ МАЛЯРА ---

@login_required
def painter_order_detail(request, pk):
    """Сторінка маляра з оптимізованими запитами."""
    order = get_object_or_404(Order, pk=pk)
    
    # ВИПРАВЛЕНО: додано select_related, щоб не робити 100 запитів для кожної деталі
    paint_jobs = ServiceJob.objects.filter(
        order=order, 
        category__name='Малярні роботи'
    ).select_related('element_item', 'element_loc', 'operation', 'operation_modifier')
    
    paint_ops = Operation.objects.filter(category__name='Малярні роботи').prefetch_related('modifiers')
    
    catalog_data = []
    for op in paint_ops:
        mods = [{"id": m.id, "name": m.name} for m in op.modifiers.all()]
        catalog_data.append({"id": op.id, "name": op.name, "modifiers": mods})

    return render(request, 'bodypaint/painter_detail.html', {
        'order': order,
        'paint_jobs': paint_jobs,
        'catalog_json': json.dumps(catalog_data),
        'elements': BodyElement.objects.all(),
    })

# --- 3. API ДЛЯ ДОДАВАННЯ РОБІТ МАЛЯРОМ ---

@login_required
def add_job_api(request):
    """API для маляра: додає роботу зі статусом 'is_approved=False'."""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            order = get_object_or_404(Order, id=data.get('order_id'))
            op = get_object_or_404(Operation, id=data.get('op_id'))
            el = get_object_or_404(BodyElement, id=data.get('el_id'))
            
            # Створюємо роботу з мітками для майстра
            ServiceJob.objects.create(
                order=order,
                operation=op,
                element_item=el,
                category=op.category,
                price=get_operation_price(op, order.car.car_class, el, None),
                is_approved=False,       # Очікує апруву майстра
                added_by_painter=True    # Хто саме додав
            )
            return JsonResponse({'status': 'success'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    
    return JsonResponse({'status': 'error', 'message': 'Only POST allowed'}, status=405)