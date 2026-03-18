
from django.http import HttpResponse 
from django.shortcuts import render, get_object_or_404


from main.forms import ServiceJobForm
from workshop.models import Client, Car, OperationModifier, Order, ServiceJob
from workshop.forms import ClientForm, CarForm, OrderForm, ServiceJobMultiForm
from workshop.services import job_services # Припускаю, що ти їх створив

from .mixins import AjaxCreateView


def load_modifiers(request):
    operation_id = request.GET.get('operation')
    form = ServiceJobMultiForm()

    if operation_id:
        form.fields['operation_modifier'].queryset = OperationModifier.objects.filter(
            operation_id=operation_id
        ).order_by('name')
    
    # Використовуємо звичайний render з маленьким шаблоном
    return render(request, 'workshop/partials/modifier_field.html', {'form': form})

# Додавання клієнта - 2 рядки коду!
class ClientCreateView(AjaxCreateView):
    model = Client
    form_class = ClientForm

# Додавання авто
class CarCreateView(AjaxCreateView):
    model = Car
    form_class = CarForm

# Додавання наряду
class OrderCreateView(AjaxCreateView):
    model = Order
    form_class = OrderForm

class ServiceJobCreateView(AjaxCreateView):
    model =ServiceJob
    form_class = ServiceJobForm

    def form_valid(self, form):
        # 🔥 МАГІЯ ТУТ:
        # Ми беремо 'pk' з URL (це ID наряду: orders/5/create)
        # і записуємо його в поле order_id нової роботи.
        form.instance.order_id = self.kwargs['pk']
        
        return super().form_valid(form)


from django.shortcuts import get_object_or_404
from django.http import HttpResponse
from workshop.models import Order, ServiceJob, OperationCategory, Operation, OperationModifier, BodyElement
from workshop.services.price_services import get_operation_price

from django.views.generic import CreateView # Використовуємо чистий CreateView
from django.http import HttpResponse

class ServiceJobMultiCreateView(CreateView):
    form_class = ServiceJobMultiForm
    template_name = 'workshop/modals/audatex_matrix_form.html'

    def get_form_kwargs(self):
        # Очищаємо від instance, щоб звичайна Form не "падала"
        kwargs = super().get_form_kwargs()
        kwargs.pop('instance', None)
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Передаємо категорії для нашої Audatex-матриці
        context['categories'] = OperationCategory.objects.prefetch_related(
            'operations__modifiers'
        ).all()
        return context

    def form_valid(self, form):
        # Наша ручна логіка створення пачки записів
        
        order = get_object_or_404(Order, pk=self.kwargs.get('pk'))
        element = form.cleaned_data['element_item']
        element_loc = form.cleaned_data['element_loc']
        selected_jobs = self.request.POST.getlist('selected_jobs')
        # --- ТИМЧАСОВИЙ ДЕБАГ ---
        print("--- DEBUG START ---")
        print(f"Всього вибрано елементів: {len(selected_jobs)}")
        print(f"Дані з форми (елемент): {form.cleaned_data.get('element_item')}")
        print(f"Дані з форми (element_loc): {form.cleaned_data.get('element_loc')}")
        print(f"Список ID робіт: {selected_jobs}")
        print("--- DEBUG END ---")
    # ------------------------
        for item in selected_jobs:
            try:
                op_id, mod_id = map(int, item.split('-'))
                op = Operation.objects.get(id=op_id)
                modifier = OperationModifier.objects.get(id=mod_id) if mod_id > 0 else None
                
                # Створюємо записи прямо в БД
                ServiceJob.objects.create(
                    order=order,
                    operation=op,
                    operation_modifier=modifier,
                    element_item=element,
                    element_loc=element_loc,
                    category=op.category,
                    price=get_operation_price(op, order.car.car_class, element, modifier)
                )
            except Exception as e:
                print(f"Помилка: {e}")

        # Повертаємо 204 для HTMX, щоб закрити модалку та оновити список
        response = HttpResponse(status=204)
        response['HX-Refresh'] = 'true'  # Це змусить браузер перезавантажити сторінку
        return response