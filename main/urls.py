

from django.urls import path
from . import views

app_name = 'main'

urlpatterns = [
    path('order/new/', views.create_order, name='create_order'),
    path('order/<int:pk>/', views.order_detail, name='order_detail'),
    path('order/<int:pk>/add-detail/', views.add_detail_to_order, name='add_detail_to_order'),
    path('detail/<int:pk>/edit/', views.edit_detail, name='edit_detail'),
    path('detail/<int:pk>/delete/', views.delete_detail, name='delete_detail'),

    # Маршрути для керування шаблонами (Варіант Б)
    path('presets/', views.manage_presets, name='manage_presets'),
    path('presets/add/', views.edit_preset, name='edit_preset'),  # Створення нового
    path('presets/<int:pk>/edit/', views.edit_preset, name='edit_preset'), # Редагування
    path('presets/<int:pk>/delete/', views.delete_preset, name='delete_preset'),
]