
from django.urls import path
from . import views

app_name = 'invoce'

urlpatterns = [
    path(' /', views.index, name='index'),
    path('invoce-detail/<int:pk>', views.invoce_detail, name='invoce_detail')
]