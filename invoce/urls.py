
from django.urls import path
from invoce import views

app_name = 'invoce'

urlpatterns = [
    path(' ', views.index, name='index'),
    path("", views.invoce_list, name="invoce_list"),
    path("create/", views.index, name="invoce_create"),
    path("<int:pk>/", views.invoce_detail, name="invoce_detail"),
    
    # Нові шляхи для двокрокового додавання робіт:
    path("<int:pk>/add-parts/", views.select_parts_view, name="select_parts"),
    path("<int:pk>/add-works/", views.select_works_view, name="select_works"),
    path("<int:pk>/job/<int:job_id>/delete/", views.delete_order_job, name="delete_order_job"),
]