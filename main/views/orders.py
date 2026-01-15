from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Sum, F
from main.models import Order, JobMaterial, ServiceJob
from main.forms import OrderForm




# Головна сторінка
def index(request):   
    return render(request, 'main/index.html')

# ордер ліст
def order_list(request):
    order = Order.objects.all()
    return render(request, 'main/order_list.html', {'orders': order})

# Створення наряду
def create_order(request):
    if request.method == 'POST':
        form = OrderForm(request.POST)
        if form.is_valid():
            order = form.save()
            return redirect('main:order_detail', pk=order.pk) 
    else:
        form = OrderForm()
    return render(request, 'main/order_form.html', {'form': form})


def order_detail(request, pk):
    order = get_object_or_404(Order.objects.prefetch_related(
            'jobs',
            'jobs__order',
            ), 
        pk=pk)
    return render(request, 'main/order_detail.html', {
        'order': order, 
    })

def delete_order(request, pk):
    order = get_object_or_404(Order, pk=pk)
    order.delete()
    return redirect('main:order_list')