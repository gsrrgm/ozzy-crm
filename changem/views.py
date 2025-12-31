import calendar
from datetime import date
from django.shortcuts import render, redirect, get_object_or_404
from .models import Habit, HabitDay
from .forms import HabitDayFormSet

def create_habit(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        habit = Habit.objects.create(name=name)
        
        # Рахуємо дні в поточному місяці
        year, month = date.today().year, date.today().month
        days_in_month = calendar.monthrange(year, month)[1]
        
        # Створюємо дні в базі
        for d in range(1, days_in_month + 1):
            HabitDay.objects.create(habit=habit, day_number=d)
            
        return redirect('changem_app:changem') # або назад на ту саму сторінку
    all_habits = Habit.objects.all().prefetch_related('days')
    
    return render(request, 'changem/changem.html', { "habits" : all_habits })


def delete_habit(request, habit_id):
    if request.method == 'POST':
        habit = get_object_or_404(Habit, id=habit_id)
        habit.delete()
    return redirect('changem_app:changem') # вкажіть назву вашої головної view