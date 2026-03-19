from django.urls import path

from workshop import views
from workshop.views import create_views, clients, cars, orders, partials


app_name = 'workshop'

urlpatterns = [
    path('', views.index, name='index'),
    # ... інші шляхи ...
    # ==========================
    # 👥 КЛІЄНТИ (Clients)
    # ==========================
    # Список (SearchMixin + ListView)
    path('clients/', clients.ClientListView.as_view(), name='client_list'),
    
    # Деталі (DetailView) - <int:pk> обов'язково!
    path('clients/<int:pk>/', clients.ClientDetailView.as_view(), name='client_detail'),
    
    # Додавання (AjaxCreateView)
    path('clients/add/', create_views.ClientCreateView.as_view(), name='create_client'),


    # ==========================
    # 🚗 АВТОМОБІЛІ (Cars)
    # ==========================
    # Список (якщо є)
    path('cars/', cars.CarListView.as_view(), name='car_list'),
    
    # Деталі
    path('cars/<int:pk>/', cars.CarDetailView.as_view(), name='car_detail'),
    
    # Додавання
    path('cars/add/', create_views.CarCreateView.as_view(), name='create_car'),


    # ==========================
    # 📋 НАРЯДИ (Orders)
    # ==========================
    # Список
    path('orders/', orders.OrderListView.as_view(), name='order_list'),

    # Деталі (Найскладніша сторінка з табами)
    path('orders/<int:pk>/', orders.OrderDetailView.as_view(), name='order_detail'),

    # Додавання
    path('orders/add/', create_views.OrderCreateView.as_view(), name='create_order'),

    path('orders/<int:pk>/create', create_views.ServiceJobCreateView.as_view(), name='create_job'),
    path('ajax/load-modifiers/', partials.load_modifiers, name='load_modifiers'),
    # workshop/urls.py
    path('orders/<int:pk>/add-multi/', create_views.ServiceJobMultiCreateView.as_view(), name='create_job_multi'),
]