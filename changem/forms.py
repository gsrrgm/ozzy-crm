from django import forms
from django.forms import inlineformset_factory
from .models import Habit, HabitDay

# Створюємо набір форм для днів всередині однієї звички
HabitDayFormSet = inlineformset_factory(
    Habit, HabitDay, 
    fields=('is_done',), 
    extra=0,            # Кількість порожніх форм (ми додамо їх динамічно)
    can_delete=False
)