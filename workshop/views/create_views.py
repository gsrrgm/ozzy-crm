from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.generic import CreateView

from workshop.models import Client, Order, ServiceJob, Car
from directory.models import OperationCategory, Operation, OperationModifier
from workshop.forms import ClientForm, CarForm, OrderForm, ServiceJobMultiForm, ServiceJobForm

from .mixins import AjaxCreateView
from workshop.services.price_services import get_operation_price



# Прості в'юхи для створення об'єктів через Ajax
class ClientCreateView(AjaxCreateView):
    model = Client
    form_class = ClientForm

class CarCreateView(AjaxCreateView):
    model = Car
    form_class = CarForm

    def form_invalid(self, form):
        # Якщо форма невалідна (наприклад, дубль), повертаємо статус 200 
        # HTMX замінить вміст модалки на цей HTML з помилками
        return render(self.request, self.template_name, {'form': form}, status=200)

class OrderCreateView(AjaxCreateView):
    model = Order
    form_class = OrderForm

class ServiceJobCreateView(AjaxCreateView):
    model = ServiceJob
    form_class = ServiceJobForm

    def form_valid(self, form):
        # Прив'язуємо роботу до наряду через ID з URL
        form.instance.order_id = self.kwargs['pk']
        return super().form_valid(form)


class ServiceJobMultiCreateView(CreateView):
    """Матричне створення робіт (Audatex Style)"""
    form_class = ServiceJobMultiForm
    template_name = 'workshop/modals/audatex_matrix_form.html'

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs.pop('instance', None)
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Оптимізуємо запит до дерева категорій
        context['categories'] = OperationCategory.objects.prefetch_related(
            'operations__modifiers'
        ).all()
        return context

    def form_valid(self, form):
        order = get_object_or_404(Order, pk=self.kwargs.get('pk'))
        element = form.cleaned_data['element_item']
        element_loc = form.cleaned_data.get('element_loc')
        selected_jobs = self.request.POST.getlist('selected_jobs')

        jobs_to_create = []
        
        for item in selected_jobs:
            try:
                # Розбираємо рядок 'ID_операції-ID_модифікатора'
                op_id, mod_id = map(int, item.split('-'))
                
                # В ідеалі ці об'єкти краще закешувати, але для невеликих пачок це ок
                op = Operation.objects.get(id=op_id)
                modifier = OperationModifier.objects.get(id=mod_id) if mod_id > 0 else None
                
                # Формуємо об'єкт у пам'яті
                job = ServiceJob(
                    order=order,
                    operation=op,
                    operation_modifier=modifier,
                    element_item=element,
                    element_loc=element_loc,
                    category=op.category,
                    price=get_operation_price(op, order.car.car_class, element, modifier)
                )
                jobs_to_create.append(job)
                
            except (ValueError, Operation.DoesNotExist, OperationModifier.DoesNotExist):
                continue

        # Пакетне збереження одним SQL-запитом
        if jobs_to_create:
            ServiceJob.objects.bulk_create(jobs_to_create)

        # HTMX відповідь для закриття модалки
        response = HttpResponse(status=204)
        response['HX-Refresh'] = 'true' 
        return response