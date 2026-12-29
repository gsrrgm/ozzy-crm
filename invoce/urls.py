
from django.urls import path
from invoce import views

app_name = 'invoce'

urlpatterns = [
    
    path("", views.invoce_list, name="invoce_list"),
    path("create/", views.invoce_create, name="invoce_create"),
    path("api/car-lookup/", views.api_car_lookup, name="api_car_lookup"),
    path("<int:pk>/", views.invoce_detail, name="invoce_detail"),
    path("<int:pk>/edit/", views.invoce_edit, name="invoce_edit"),
    
    path("<int:pk>/job/<int:job_id>/delete/", views.delete_order_job, name="delete_order_job"),
    # URL для AJAX/JSON збереження робіт і деталей
    path('order/<int:pk>/api/add-works/', views.api_add_works_to_order, name='api_add_works'),
    path('order/<int:pk>/constructor/', views.order_constructor_view, name='order_constructor'),
    path('paint-mixing/', views.paint_mixing_view, name='paint_mixing'),
    path('api/paint-mixing/calculate/', views.api_paint_mix_calculate, name='api_paint_mix_calculate'),
    path('materials-calculator/', views.material_calculator_view, name='material_calculator'),
    path('order/<int:pk>/materials/', views.material_calculator_view, name='order_material_calculator'),
    path('order/<int:pk>/api/materials/save/', views.api_save_order_materials, name='api_save_order_materials'),
    path('order/<int:pk>/api/materials/write-off/', views.api_write_off_order_materials, name='api_write_off_order_materials'),
    path('api/materials/recipe/expand/', views.api_expand_material_recipe, name='api_expand_material_recipe'),
    path('api/materials/templates/save/', views.api_save_material_template, name='api_save_material_template'),
    path('api/materials/templates/<int:template_id>/apply/', views.api_apply_material_template, name='api_apply_material_template'),
    path('api/materials/templates/<int:template_id>/delete/', views.api_delete_material_template, name='api_delete_material_template'),
]