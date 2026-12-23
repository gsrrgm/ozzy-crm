
from django.urls import path
from invoce import views

app_name = 'invoce'

urlpatterns = [
    
    path("", views.invoce_list, name="invoce_list"),
    path("create/", views.invoce_create, name="invoce_create"),
    path("api/car-lookup/", views.api_car_lookup, name="api_car_lookup"),
    path("<int:pk>/", views.invoce_detail, name="invoce_detail"),
    path("<int:pk>/edit/", views.invoce_edit, name="invoce_edit"),
    
    path("<int:pk>/job/<int:job_id>/delete/", views.delete_order_job, name="delete_order_job"),
    # URL для AJAX/JSON збереження робіт і деталей
    path('order/<int:pk>/api/add-works/', views.api_add_works_to_order, name='api_add_works'),
    path('order/<int:pk>/constructor/', views.order_constructor_view, name='order_constructor'),
    path('paint-mixing/', views.paint_mixing_view, name='paint_mixing'),
    path('api/paint-mixing/calculate/', views.api_paint_mix_calculate, name='api_paint_mix_calculate'),
]