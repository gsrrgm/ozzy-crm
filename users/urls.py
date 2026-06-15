from django.urls import path
from . import views

app_name = 'users'

urlpatterns = [
    path('', views.hero_page, name='hero'),
    path('auth-check/', views.root_redirect, name='root_check'), # Перейменуй стару функцію редиректу
    path('auth/', views.auth_page, name='auth_page'),
    path('api/login/', views.api_login, name='api_login'),
    path('api/register/', views.api_register, name='api_register'),
    path('logout/', views.user_logout, name='logout'),
]