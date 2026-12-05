
from django.urls import path
from invoce import views

app_name = 'invoce'

urlpatterns = [
    
    path("", views.invoce_list, name="invoce_list"),
    path("create/", views.invoce_create, name="invoce_create"),
    path("<int:pk>/", views.invoce_detail, name="invoce_detail"),
    
    # Нові шляхи для двокрокового додавання робіт:
    path("<int:pk>/add-parts/", views.select_parts_view, name="select_parts"),
    path("<int:pk>/add-works/", views.select_works_view, name="select_works"),
    path("<int:pk>/job/<int:job_id>/delete/", views.delete_order_job, name="delete_order_job"),
    # URL для AJAX/JSON збереження робіт і деталей
    path('order/<int:pk>/api/add-works/', views.api_add_works_to_order, name='api_add_works'),
    path('order/<int:pk>/constructor/', views.order_constructor_view, name='order_constructor'),
]