from django.shortcuts import render
from main.models import Car

# ==========================================
# 🚗 СПИСОК АВТОМОБІЛІВ (ГЛОБАЛЬНИЙ)
# ==========================================

def car_list(request):
    """Виводить список всіх автомобілів у базі"""
    # select_related оптимізує запит, підтягуючи власників одразу
    cars = Car.objects.select_related('owner').all().order_by('-id')
    
    return render(request, 'main/cars/car_list.html', {'cars': cars})