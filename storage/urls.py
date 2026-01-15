from django.urls import path
from . import views

app_name = 'storage'  # <--- ЦЕ ОБОВ'ЯЗКОВО!

urlpatterns = [
    # ... твої інші шляхи ...
    path('material-autocomplete/', views.MaterialAutocomplete.as_view(), name='material-autocomplete'),
]