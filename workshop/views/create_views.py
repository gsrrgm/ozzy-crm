
from django.http import HttpResponse 
from django.shortcuts import get_object_or_404


from workshop.models import Client, Car, Order, ServiceJob
from workshop.forms import ClientForm, CarForm, OrderForm, ServiceJobForm, ServiceJobMultiForm
from workshop.selectors import get_operations_list
from workshop.services import job_services # Припускаю, що ти їх створив

from .mixins import AjaxCreateView
from workshop import services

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


class ServiceJobMultiCreateView(CarCreateView):
    model = ServiceJob
    form_class = ServiceJobMultiForm
    template_name = 'workshop/modals/universal_form.html' # Твій файл модалки

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['operations'] = get_operations_list() # Викликаємо наш новий селектор
        return context

    def form_valid(self, form):
        # 1. Отримуємо замовлення безпечно через ID з URL
        order_id = self.kwargs.get('pk')
        order = get_object_or_404(Order, pk=order_id)

        # 2. Отримуємо інші дані з валідної форми
        element = form.cleaned_data['element_item']
        
        # 3. ПАРСИМО ДАНІ З ДЕРЕВА (checkboxes)
        # У шаблоні чекбокси матимуть name="selected_jobs" 
        # і value="op_id-mod_id"
        selected_pairs = self.request.POST.getlist('selected_jobs')
        
        formatted_data = []
        for pair in selected_pairs:
            # pair це "opid-modid"
            try:
                op_id, mod_id = map(int, pair.split('-'))
                formatted_data.append((op_id, mod_id))
            except ValueError:
                continue

        # 4. Виклик сервісу для створення робіт
        job_services.create_bulk_jobs_from_tree(
            order=order,
            tree_data=formatted_data,
            element_item=element
        )
        
        # 5. Повертаємо відповідь
        return HttpResponse(
            status=204, 
            headers={
                'HX-Trigger': 'jobListChanged, modalSuccess' 
            }
        )
    def get_form_kwargs(self):
        """Видаляємо 'instance' з аргументів, бо форма не ModelForm"""
        kwargs = super().get_form_kwargs()
        kwargs.pop('instance', None)  # Видаляємо instance, якщо він там є
        return kwargs