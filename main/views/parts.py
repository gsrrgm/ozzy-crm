from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Q 
from django.db.models import Sum, F, DecimalField

from main.models import Order, SparePart
from main.forms import SparePartForm

# ==========================================
# 📦 ЗАПЧАСТИНИ (У НАРЯДІ)
# ==========================================

def create_part(request, pk):
    """Додає запчастину до конкретного наряду"""
    order = get_object_or_404(Order, pk=pk)
    
    if request.method == 'POST':
        form = SparePartForm(request.POST)
        if form.is_valid():
            part = form.save(commit=False)
            part.order = order # Прив'язуємо до замовлення
            part.save()
            # Повертаємо на сторінку замовлення, на вкладку #parts
            return redirect(f'/order/{order.pk}/#parts')
            
    return redirect('main:order_detail', pk=pk)


def delete_part(request, pk):
    """Видаляє запчастину"""
    part = get_object_or_404(SparePart, pk=pk)
    
    # Запам'ятовуємо ID ордера, щоб повернутись назад
    # (Якщо part.order є None, значить деталь була на складі)
    order_pk = part.order.pk if part.order else None
    
    part.delete()
    
    if order_pk:
        return redirect(f'/order/{order_pk}/#parts')
    else:
        # Якщо видалили зі складу
        return redirect('main:warehouse')


# ==========================================
# 🏭 СКЛАД (WAREHOUSE)
# ==========================================

def warehouse_list(request):
    """
    Показує список запчастин, які НЕ прив'язані до жодного замовлення
    (тобто лежать на складі вільно).
    """
    # filter(order__isnull=True) означає "ті, у яких поле order пусте"
    items = SparePart.objects.filter(order__isnull=True)
    
    # Пошук
    query = request.GET.get('q')
    if query:
        items = items.filter(name__icontains=query)

    return render(request, 'main/warehouse/warehouse.html', {
        'items': items, 
        'query': query
    })


# ==========================================
#.  СКЛАД (загальне)
# ==========================================

# 1. ДОДАВАННЯ НА СКЛАД (БЕЗ ОРДЕРА)
def create_warehouse_item(request):
    if request.method == 'POST':
        form = SparePartForm(request.POST)
        if form.is_valid():
            part = form.save(commit=False)
            part.order = None  # Явно вказуємо, що наряду немає
            part.status = 'stock' # За замовчуванням "На складі"
            part.save()
            return redirect('main:warehouse')
    
    # Якщо хтось спробує відкрити сторінку GET-ом, просто кинемо назад
    return redirect('main:warehouse')


# 2. РЕДАГУВАННЯ ЗАПЧАСТИНИ (УНІВЕРСАЛЬНЕ)
def edit_part(request, pk):
    part = get_object_or_404(SparePart, pk=pk)
    
    if request.method == 'POST':
        form = SparePartForm(request.POST, instance=part)
        if form.is_valid():
            form.save()
            
            # Логіка повернення:
            # Якщо деталь прив'язана до ордера -> повертаємось в ордер
            if part.order:
                return redirect(f'/order/{part.order.pk}/#parts')
            # Якщо деталь складська -> повертаємось на склад
            else:
                return redirect('main:warehouse')
    
    # Для GET запиту (якщо ми захочемо окрему сторінку редагування, 
    # але поки ми будемо юзати це тільки для POST з модалки або форми)
    # Щоб не ускладнювати, поки редірект
    return redirect('main:warehouse')


# from django.shortcuts import redirect, get_object_or_404
# # 
# # main/views/orders.py
# from main.models import Order
# from ..forms import SparePartForm # Імпорт

# def create_part(request, pk):
#     order = get_object_or_404(Order, pk=pk)
    
#     if request.method == 'POST':
#         form = SparePartForm(request.POST)
#         if form.is_valid():
#             part = form.save(commit=False)
#             part.order = order
#             part.save()
#             return redirect(f'/order/{order.pk}/#parts') # 🔥 Повертаємо на вкладку запчастин
            
#     return redirect('main:order_detail', pk=pk)