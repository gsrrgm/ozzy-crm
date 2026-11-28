from django.urls import path

from sandbox import views

app_name = 'sandbox'

urlpatterns = [
    

    
    # Головна сторінка пісочниці зі списком
    path('', views.ItemListView.as_view(), name='list'),

    path('my_template_peration/', views.my_view, name='my_view'),

    
    # Шлях для видалення (саме сюди HTMX буде штовхати POST-запит)
    path('delete/<int:pk>/', views.delete_item, name='delete'),

    path('create/', views.create_item, name='create'),

    #path('matrix/', views.SandboxMatrixView.as_view(), name='sandbox_matrix'),

    # sandbox/urls.py
    #path('full-matrix/', views.SandboxFullPageView.as_view(), name='sandbox_full_matrix'),

    # НОВІ РЕВОЛЮЦІЙНІ УРЛИ
    path('js-matrix/', views.sandbox_js_matrix, name='js_matrix'),
    path('js-matrix/save/', views.save_js_queue, name='save_js_queue'),

    path('auth/', views.sandbox_auth_page, name='auth_page'),
    path('auth/api/login/', views.api_login, name='api_login'),
    path('auth/api/register/', views.api_register, name='api_register'),
    #path('one-ci/', views.OneCiView.as_view(), name='one_ci')
    # Сторінка інтерфейсу
    path('one-ci/', views.one_ci_page, name='one_ci'),
    
    # API ендпоінт для JS
    path('api/add-job/', views.add_job_minimal, name='add_job_minimal'),
    path('api/save-js-queue/', views.save_js_queue, name='save_js_queue'),

    path('client-list-view/', views.client_list_view, name='client_list_view'),
    path('car-list-view/', views.car_list_view, name='car_list_view'),


    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('jobs/', views.jobs_view, name='jobs'),

    # Універсальні API ендпоінти
    # Твій JS буде звертатися до /api/clients/add/ або /api/cars/update/
    path('api/<str:item_type>/add/', views.api_save_item, name='api_add'),
    path('api/<str:item_type>/update/', views.api_save_item, name='api_update'),
    path('client/', views.client_view, name='client'),
    
]
