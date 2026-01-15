from django.urls import path
from . import views

# Цей рядок важливий для namespace 'main'
app_name = 'main'

urlpatterns = [
    # Головна і створення
    path('', views.index, name='index'),
    path('orders/', views.order_list, name='order_list'),
    path('order/<int:pk>/delete/', views.delete_order, name='delete_order'),
    path('create/', views.create_order, name='create_order'),
    
    # Деталі наряду і додавання робіт
    path('order/<int:pk>/', views.order_detail, name='order_detail'),
    #path('<int:pk>/add_detail/', views.add_detail, name='add_detail'),
    path('order/<int:pk>/new_job/', views.add_job_step1, name='add_job_step1'),
    
    path('job/<int:pk>/delete/', views.delete_job, name='delete_job'),
    
    # КРОК 2: Наповнювати матеріалами
    path('job/<int:job_pk>/add_materials/', views.add_materials_step2, name='add_materials_step2'),
    path('material/<int:pk>/update_qty/', views.update_material_quantity, name='update_material_qty'),
    # Додатково: Видалити матеріал (якщо тицьнув не туди)
    path('material/<int:material_pk>/delete/', views.delete_material_step2, name='delete_material_step2'),
    path('job/<int:job_pk>/apply-preset/<int:preset_pk>/', views.apply_preset, name='apply_preset'),
    # Зберегти поточний набір як пресет
    path('job/<int:job_pk>/save-preset/', views.save_preset_from_job, name='save_preset'),
    
    # Видалити пресет (job_pk потрібен, щоб повернутися назад на сторінку роботи)
    path('job/<int:job_pk>/delete-preset/<int:preset_pk>/', views.delete_preset, name='delete_preset'),
    # Для створення роботи з пресету (на Step 1)
    path('order/<int:order_pk>/create-from-preset/<int:preset_pk>/', views.create_job_from_preset, name='create_job_from_preset'),

    
]