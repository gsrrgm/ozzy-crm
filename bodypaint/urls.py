from django.urls import path
from . import views

app_name = 'bodypaint'

urlpatterns = [
    # 1. Список усіх активних нарядів (машин) у цеху
    path('orders/', views.order_list_paint, name='order_list'),
    
    # 2. Сторінка конкретної машини для маляра (деталі + додавання робіт)
    path('order/<int:pk>/', views.painter_order_detail, name='order_detail'),
    
    # 3. API для додавання "допів" маляром (зі статусом is_approved=False)
    path('api/add-job/', views.add_job_api, name='add_job_api'),
]