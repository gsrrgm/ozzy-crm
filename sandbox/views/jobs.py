from django.shortcuts import render
import json
from directory.models import Location, Operation

from django.shortcuts import render
from directory.models import BodyElement

def my_view(request):

   # Отримуємо всі деталі разом із їхніми локаціями, щоб не робити зайвих запитів до бази
    elements = BodyElement.objects.select_related('location').all()

    data_for_js = []
    for el in elements:
        # Назва групи — це назва локації, або "-" якщо локації нема
        group_name = el.location.name if el.location else "Інші"
        
        data_for_js.append({
            "value": el.id, 
            "text": group_name, 
            "group": el.name  # <--- Оце створює <optgroup> автоматично!
        })

    context = {
        'elements_json': data_for_js,
    }

    return render(request, 'sandbox/my_template_peration.html', context)

