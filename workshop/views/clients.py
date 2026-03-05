# workshop/views/clients.py
from django.views.generic import ListView, DetailView
from workshop.models import Client
from workshop.views.mixins import SearchMixin # Наш новий міксін

class ClientListView(SearchMixin, ListView):
    model = Client
    template_name = "workshop/clients/client_list.html"
    paginate_by = 11  # Кількість на сторінці
    
    # Налаштування пошуку (Mixin сам все зробить)
    search_fields = ['first_name', 'last_name', 'phone'] 
    
    # Сортування
    ordering = ['-id']

class ClientDetailView(DetailView):
    model = Client
    template_name = "workshop/clients/client_detail.html"
    context_object_name = 'client'