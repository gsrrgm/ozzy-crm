
from django.urls import path
from invoce import views

app_name = 'invoce'

urlpatterns = [
    path(' ', views.index, name='index'),
    path('invoce-detail/<int:pk>', views.invoce_detail, name='invoce_detail'),
    path('invoce-added/<int:pk>', views.invoce_added, name='invoce_added'),
    path('invoce-list/', views.invoce_list, name='invoce_list'),
]