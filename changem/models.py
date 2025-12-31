from django.db import models

class Habit(models.Model):
    name = models.CharField(max_length=100)

class HabitDay(models.Model):
    habit = models.ForeignKey(Habit, on_delete=models.CASCADE, related_name='days')
    day_number = models.IntegerField()
    is_done = models.BooleanField(default=False)