from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.views.decorators.http import require_POST

from main.forms import CarForm, ClientForm, OrderForm
from main.models import Client, Car



def client_list(request):
    """Виводить список всіх клієнтів"""
    clients = Client.objects.prefetch_related('orders', 'cars').all()
    client_form = ClientForm()
    
    return render(request, 'main/clients/client_list.html', {
        'clients': clients, 
        'client_form': client_form
    })


def client_detail(request, pk):
    """Сторінка клієнта: його авто, замовлення та форми"""
    client = get_object_or_404(Client.objects.prefetch_related('orders', 'cars'), pk=pk)
    
    # Форма замовлення доступна тільки якщо у клієнта є авто
    if client.cars.exists():
        order_form = OrderForm(client=client) 
    else:
        order_form = None

    context = {
        'client': client,
        'total_orders': client.orders.count(),
        'car_form': CarForm(),
        'order_form': order_form,
        'cars': Car.objects.all()  # Можливо, тут треба фільтр, але залишив як було
    }
    return render(request, 'main/clients/client_detail.html', context)


# ==========================================
# ⚙️ API / ДІЇ (JSON)
# ==========================================

def create_client_api(request):
    """Створення клієнта через AJAX (модалка)"""
    if request.method == 'POST':
        form = ClientForm(request.POST)
        if form.is_valid():
            form.save()
            return JsonResponse({'success': True})
        else:
            return JsonResponse({'success': False, 'errors': form.errors}, status=400)
    
    return JsonResponse({'success': False}, status=405)


@require_POST
def delete_client_api(request, pk):
    """Видалення клієнта"""
    client = get_object_or_404(Client, pk=pk)
    client.delete()
    return JsonResponse({'success': True})


# ==========================================
# 🚗 РОБОТА З АВТО
# ==========================================

def add_car_to_client(request, pk):
    """Додавання авто конкретному клієнту"""
    client = get_object_or_404(Client, pk=pk)
    
    if request.method == 'POST':
        form = CarForm(request.POST)
        if form.is_valid():
            car = form.save(commit=False)
            car.owner = client
            car.save()
            return redirect('main:client_detail', pk=pk)
    
    return redirect('main:client_detail', pk=pk)




