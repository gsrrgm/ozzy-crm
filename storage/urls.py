from django.urls import path
from . import views

app_name = "storage"

urlpatterns = [
    path("", views.material_list, name="material_list"),
    path("api/material/<int:pk>/adjust/", views.api_adjust_stock, name="api_adjust_stock"),
    path("api/material/save/", views.api_save_material, name="api_create_material"),
    path("api/material/<int:pk>/save/", views.api_save_material, name="api_update_material"),
    path("api/material/<int:pk>/delete/", views.api_delete_material, name="api_delete_material"),
    path("api/category/create/", views.api_create_category, name="api_create_category"),
    path("api/brand/create/", views.api_create_brand, name="api_create_brand"),
    path("material-autocomplete/", views.MaterialAutocomplete.as_view(), name="material-autocomplete"),
    path("search-materials/", views.search_materials, name="search_materials"),
    path("material-row/<int:pk>/", views.get_material_row, name="get_material_row"),
]
