# workshop/views/edit_views.py
from django.http import HttpResponse
from django.views.generic import UpdateView, DeleteView


from workshop.forms import ServiceJobForm
from .mixins import AjaxCreateView, AjaxDeleteMixin # Він уже вміє обробляти форми через Ajax
from workshop.models import Client, Car, Order, ServiceJob

# РЕДАГУВАННЯ (використовуємо твій AjaxCreateView, бо логіка збігається)
class ClientUpdateView(AjaxCreateView, UpdateView):
    model = Client
    fields = ['first_name', 'last_name', 'phone']

class CarUpdateView(AjaxCreateView, UpdateView):
    model = Car
    fields = ['license_plate', 'vin', 'brand', 'model', 'year', 'car_class']

class OrderUpdateView(AjaxCreateView, UpdateView):
    model = Order
    fields = ['status', 'stage', 'description']

class ServiceJobUpdateView(AjaxCreateView, UpdateView):
    """Редагування конкретної роботи (ціна, примітка, модифікатор)"""
    model = ServiceJob
    form_class = ServiceJobForm
    
    # AjaxCreateView вже містить logic для повернення 204 status 
    # та тригера 'modalSuccess', тому додаткові методи не потрібні.

# ВИДАЛЕННЯ РОБОТИ (ServiceJob)
class ServiceJobDeleteView(AjaxDeleteMixin, DeleteView):
    model = ServiceJob
    
    def get_success_url(self):
        # Це "запасний аеродром" для звичайних запитів
        return f'/workshop/order/{self.object.order.pk}/'

    def delete(self, request, *args, **kwargs):
        # Якщо запит від HTMX, міксин уже повертає HttpResponse("")
        # Але ми додамо перевірку, щоб видалення не йшло далі по ланцюжку Django
        if request.headers.get('HX-Request'):
            self.object = self.get_object()
            self.object.delete()
            response = HttpResponse("")
            response['HX-Trigger'] = 'orderUpdated'
            return response
        return super().delete(request, *args, **kwargs)
    

class OrderDeleteView(AjaxDeleteMixin, DeleteView):
    model = Order

class ClientDeleteView(AjaxDeleteMixin, DeleteView):
    model = Client

class CarDeleteView(AjaxDeleteMixin, DeleteView):
    model = Car