from django.urls import path

from . import views


app_name = 'changem_app'

urlpatterns = [
    path('', views.create_habit, name='changem'),
    path('delete/<int:habit_id>/', views.delete_habit, name='delete_habit'),
]