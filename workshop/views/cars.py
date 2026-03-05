# workshop/views/clients.py
from django.views.generic import ListView, DetailView
from workshop.models import Client, Car
from workshop.views.mixins import SearchMixin # Наш новий міксін

class CarListView(SearchMixin, ListView):
    model = Car
    template_name = "workshop/cars/car_list.html"
    paginate_by = 10  # Кількість на сторінці
    
    # Налаштування пошуку (Mixin сам все зробить)
    search_fields = ['brand', 'model', 'license_plate'] 
    
    # Сортування
    ordering = ['-id']

class CarDetailView(DetailView):
    model = Car
    template_name = "workshop/cars/car_detail.html"
    context_object_name = 'cars'