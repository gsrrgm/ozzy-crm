from django.urls import path

from workshop import views
from workshop.views import create_views, clients, cars, edit_views, orders, partials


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
    path('order/<int:pk>/edit/', edit_views.OrderUpdateView.as_view(), name='order_update'),
    path('client/<int:pk>/edit/', edit_views.ClientUpdateView.as_view(), name='client_update'),
    path('car/<int:pk>/edit/', edit_views.CarUpdateView.as_view(), name='car_update'),
    path('job/<int:pk>/edit/', edit_views.ServiceJobUpdateView.as_view(), name='job_update'),
    path('order/<int:pk>/delete/', edit_views.OrderDeleteView.as_view(), name='order_delete'),
    path('client/<int:pk>/delete/', edit_views.ClientDeleteView.as_view(), name='client_delete'),
    path('car/<int:pk>/delete/', edit_views.CarDeleteView.as_view(), name='car_delete'),

    # Видалення
    path('job/<int:pk>/delete/', edit_views.ServiceJobDeleteView.as_view(), name='job_delete'),
]