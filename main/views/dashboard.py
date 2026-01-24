# main/views/dashboard.py (або orders.py)
from django.shortcuts import render, redirect, get_object_or_404
from ..models import Order

def dashboard(request):
    # 1. Беремо тільки активні замовлення (не "Готово" і не "Скасовано")
    active_orders = Order.objects.exclude(stage='done').exclude(status='canceled').select_related('car', 'client')

    # 2. Створюємо структуру для стовпчиків
    # Ключі (new, parts...) мають співпадати з тими, що в models.py
    columns = {
        'new': {'title': '📥 Прийомка', 'orders': [], 'color': 'secondary'},
        'parts': {'title': '📦 Чекає запчастин', 'orders': [], 'color': 'warning'},
        'body': {'title': '🔨 Рихтування', 'orders': [], 'color': 'danger'},
        'paint': {'title': '🎨 Фарбування', 'orders': [], 'color': 'primary'},
        'assembly': {'title': '🧩 Збірка', 'orders': [], 'color': 'info'},
    }

    # 3. Розкладаємо замовлення по стовпчиках
    for order in active_orders:
        if order.stage in columns:
            columns[order.stage]['orders'].append(order)

    return render(request, 'main/dashboard.html', {
        'columns': columns
    })



def update_stage(request, pk):
    order = get_object_or_404(Order, pk=pk)
    if request.method == 'POST':
        new_stage = request.POST.get('stage')
        if new_stage:
            order.stage = new_stage
            order.save()
    return redirect('main:order_detail', pk=pk)