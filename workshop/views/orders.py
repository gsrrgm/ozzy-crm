# workshop/views/clients.py
from django.views.generic import ListView, DetailView
from workshop.models import Order
from directory.models import OperationCategory
from workshop.views.mixins import SearchMixin # Наш новий міксін
from workshop.services.order_selectors import get_grouped_order_jobs


class OrderListView(SearchMixin, ListView):
    model = Order
    template_name = "workshop/orders/order_list.html"
    paginate_by = 10  # Кількість на сторінці
    
    # Налаштування пошуку (Mixin сам все зробить)
    #search_fields = ['brand', 'model', 'license_plate'] 
    
    # Сортування
    ordering = ['-id']



class OrderDetailView(DetailView):
    model = Order
    template_name = "workshop/orders/order_detail.html"
    context_object_name = 'order'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Просто викликаємо селектор
        context['grouped_jobs'] = get_grouped_order_jobs(self.object)
        return context