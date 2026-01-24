from django.urls import path
from . import views

app_name = 'main'

urlpatterns = [
    # ==========================================
    # 🏠 ГОЛОВНА (DASHBOARD)
    # ==========================================
    path('', views.dashboard, name='home'),             # Головна тепер = Дашборд
    path('dashboard/', views.dashboard, name='dashboard'),
    path('order/<int:pk>/update-stage/', views.update_stage, name='update_stage'), # Для перетягування

    # ==========================================
    # 👥 КЛІЄНТИ (CLIENTS)
    # ==========================================
    path('clients/', views.client_list, name='client_list'),
    path('client/<int:pk>/', views.client_detail, name='client_detail'),
    path('client/<int:pk>/add-car/', views.add_car_to_client, name='add_car_to_client'), # Виправив описку cliets
    
    # API для модалок
    path('api/create-client/', views.create_client_api, name='create_client_api'),
    path('api/delete-client/<int:pk>/', views.delete_client_api, name='delete_client_api'),

    # ==========================================
    # 🚗 АВТОМОБІЛІ (CARS)
    # ==========================================
    path('cars/', views.car_list, name='car_list'),

    # ==========================================
    # 📋 НАРЯДИ (ORDERS)
    # ==========================================
    path('orders/', views.order_list, name='order_list'),      # Список всіх (Архів)
    path('order/<int:pk>/', views.order_detail, name='order_detail'), # Головна сторінка наряду
    path('order/<int:pk>/delete/', views.delete_order, name='delete_order'),
    
    # API створення замовлення
    path('api/client/<int:client_pk>/create-order/', views.create_order_api, name='create_order_api'),

    # ==========================================
    # 🛠 РОБОТИ (JOBS)
    # ==========================================
    path('order/<int:pk>/add-catalog-job/', views.add_job_from_catalog, name='add_job_from_catalog'),
    # path('order/<int:pk>/add-job/', views.create_job, name='create_job'), # Змінив new_job на add-job для краси
    path('job/<int:pk>/delete/', views.delete_job, name='delete_job'),
    # path('order/<int:pk>/add-complex-job/', views.add_complex_job, name='add_complex_job'),
    # path('order/<int:pk>/add_defect_plus_complex_job/', views.add_defect_plus_complex_job, name='add_defect_plus_complex_job'),

    # ==========================================
    # 🎨 МАТЕРІАЛИ (WIZARD STEP 2)
    # ==========================================
    path('job/<int:job_pk>/add-materials/', views.add_materials_step2, name='add_materials_step2'),
    path('material/<int:pk>/update-qty/', views.update_material_quantity, name='update_material_qty'),
    path('material/<int:material_pk>/delete/', views.delete_material_step2, name='delete_material_step2'),

    # ==========================================
    # 📑 ПРЕСЕТИ / ШАБЛОНИ (PRESETS)
    # ==========================================
    # Застосувати шаблон до існуючої роботи
    path('job/<int:job_pk>/apply-preset/<int:preset_pk>/', views.apply_preset, name='apply_preset'),
    # Створити нову роботу одразу з шаблону (Крок 1)
    path('order/<int:order_pk>/create-from-preset/<int:preset_pk>/', views.create_job_from_preset, name='create_job_from_preset'),
    # Зберегти роботу як шаблон
    path('job/<int:job_pk>/save-preset/', views.save_preset_from_job, name='save_preset'),
    # Видалити шаблон
    path('job/<int:job_pk>/delete-preset/<int:preset_pk>/', views.delete_preset, name='delete_preset'),

    # ==========================================
    # 📦 ЗАПЧАСТИНИ (PARTS) & СКЛАД
    # ==========================================
    path('order/<int:pk>/add-part/', views.create_part, name='create_part'),
    path('part/<int:pk>/delete/', views.delete_part, name='delete_part'), 
    path('warehouse/', views.warehouse_list, name='warehouse'),
    # 📦 ЗАПЧАСТИНИ & СКЛАД БУ
    path('warehouse/add/', views.create_warehouse_item, name='create_warehouse_item'), 
    path('part/<int:pk>/edit/', views.edit_part, name='edit_part'),            
]





# from django.urls import path


# from . import views

# # Цей рядок важливий для namespace 'main'
# app_name = 'main'

# urlpatterns = [
#     # Головна і створення
#     path('', views.index, name='index'),
#     path('orders/', views.order_list, name='order_list'),
#     path('order/<int:pk>/delete/', views.delete_order, name='delete_order'),
#     # path('create/<int:pk>/to_client', views.create_order_for_client, name='create_order_for_client'),
#     path('api/client/<int:client_pk>/create-order/', views.create_order_api, name='create_order_api'),
    
    
#     # Деталі наряду і додавання робіт
#     path('order/<int:pk>/', views.order_detail, name='order_detail'),
#     #path('<int:pk>/add_detail/', views.add_detail, name='add_detail'),
#     path('order/<int:pk>/new_job/', views.create_job, name='create_job'),
    
#     path('job/<int:pk>/delete/', views.delete_job, name='delete_job'),
    
#     # КРОК 2: Наповнювати матеріалами
#     path('job/<int:job_pk>/add_materials/', views.add_materials_step2, name='add_materials_step2'),
#     path('material/<int:pk>/update_qty/', views.update_material_quantity, name='update_material_qty'),
#     # Додатково: Видалити матеріал (якщо тицьнув не туди)
#     path('material/<int:material_pk>/delete/', views.delete_material_step2, name='delete_material_step2'),
#     path('job/<int:job_pk>/apply-preset/<int:preset_pk>/', views.apply_preset, name='apply_preset'),
#     # Зберегти поточний набір як пресет
#     path('job/<int:job_pk>/save-preset/', views.save_preset_from_job, name='save_preset'),
    
#     # Видалити пресет (job_pk потрібен, щоб повернутися назад на сторінку роботи)
#     path('job/<int:job_pk>/delete-preset/<int:preset_pk>/', views.delete_preset, name='delete_preset'),
#     # Для створення роботи з пресету (на Step 1)
#     path('order/<int:order_pk>/create-from-preset/<int:preset_pk>/', views.create_job_from_preset, name='create_job_from_preset'),

#     #-----  clients -----
#     path('clients/', views.client_list, name='client_list' ),
#     path('client/<int:pk>/', views.client_detail, name='client_detail'),
#     path('api/create-client/', views.create_client_api, name='create_client_api'),
#     path('api/delete-client/<int:pk>/', views.delete_client_api, name='delete_client_api'),
#     path('cliets/<int:pk>/add_car/', views.add_car_to_client, name='add_car_to_client'),
#     # path('cliets/<int:pk>/add_order/', views.add_order_to_client, name='add_order_to_client'),

#     #-----  cars -----
#     path('cars/', views.car_list, name='car_list' ),


#     # ----- parts ------
#     path('order/<int:pk>/add-part/', views.create_part, name='create_part'),

#     #-------- dashbord ------
#     path('dashboard/', views.dashboard, name='dashboard'),
#     path('order/<int:pk>/update-stage/', views.update_stage, name='update_stage')
    
# ]