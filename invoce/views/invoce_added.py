from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from directory.models import CarClass, Operation, OperationModifier, BodyElement, Location 
from invoce.models import Order
from invoce.forms import OrderOperationbForm # Ваша форма з селектом


def invoce_added(request, pk): 
    # Отримуємо інвойс або замовлення (залежно від того, що у вас означає pk)
    order = get_object_or_404(Order, pk=pk)

    if request.method == 'POST':
        form = OrderOperationbForm(request.POST)
        if form.is_valid():
            # Зберігаємо форму і прив'язуємо до поточного інвойса/замовлення
            job = form.save(commit=False)
            job.order = order
            # job.order = order  <-- тут зв'язуєте з вашим об'єктом, якщо потрібно
            job.save()
            
            # Повертаємось на сторінку деталей
            return redirect('invoce:invoce_detail', pk=order.pk)
    else:
        form = OrderOperationbForm()

    context = {
        'orders': order,
        'form': form, # Передаємо форму в шаблон
    }
    return render(request, 'invoce/invoce_added.html', context)