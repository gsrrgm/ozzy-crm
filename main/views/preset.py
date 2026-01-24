from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from django.db import transaction

from main.models import ServiceJob, JobMaterial, Order
from preset.models import JobPreset, PresetItem

# ==========================================
# 📑 РОБОТА З ШАБЛОНАМИ (PRESETS)
# ==========================================

def create_job_from_preset(request, order_pk, preset_pk):
    """
    Створює нову роботу в наряді на основі вибраного шаблону.
    Копіює назву, ціну роботи та список матеріалів.
    """
    order = get_object_or_404(Order, pk=order_pk)
    preset = get_object_or_404(JobPreset, pk=preset_pk)

    # Використовуємо транзакцію: або створиться все, або нічого (якщо буде збій)
    with transaction.atomic():
        # 1. Створюємо саму роботу
        new_job = ServiceJob.objects.create(
            order=order,
            name=preset.name,
            work_price=preset.work_price,
            category='painting' # Зазвичай шаблони для малярки, можна змінити
        )

        # 2. Готуємо список матеріалів для масового додавання (швидше ніж цикл)
        materials_to_create = []
        for item in preset.items.all():
            materials_to_create.append(JobMaterial(
                job=new_job,
                material=item.material,
                quantity=item.quantity
            ))
        
        # Одним запитом в базу створюємо всі матеріали
        JobMaterial.objects.bulk_create(materials_to_create)

    messages.success(request, f"Створено роботу '{new_job.name}' та додано {len(materials_to_create)} матеріалів.")
    
    # Перекидаємо на крок редагування матеріалів
    return redirect('main:add_materials_step2', job_pk=new_job.pk)


def apply_preset(request, job_pk, preset_pk):
    """
    Додає матеріали з шаблону до ВЖЕ ІСНУЮЧОЇ роботи.
    """
    job = get_object_or_404(ServiceJob, pk=job_pk)
    preset = get_object_or_404(JobPreset, pk=preset_pk)

    materials_to_create = []
    for item in preset.items.all():
        materials_to_create.append(JobMaterial(
            job=job,
            material=item.material,
            quantity=item.quantity
        ))

    if materials_to_create:
        JobMaterial.objects.bulk_create(materials_to_create)
    
    messages.success(request, f"Додано {len(materials_to_create)} поз. з шаблону '{preset.name}'")
    return redirect('main:add_materials_step2', job_pk=job.pk)


def save_preset_from_job(request, job_pk):
    """
    Зберігає поточну конфігурацію роботи як новий шаблон для майбутнього використання.
    """
    job = get_object_or_404(ServiceJob, pk=job_pk)
    
    if request.method == 'POST':
        preset_name = request.POST.get('preset_name')
        
        if preset_name:
            with transaction.atomic():
                # 1. Створюємо шаблон
                new_preset = JobPreset.objects.create(
                    name=preset_name,
                    work_price=job.work_price 
                )
                
                # 2. Копіюємо матеріали
                items_to_create = []
                for job_material in job.materials_used.all():
                    items_to_create.append(PresetItem(
                        preset=new_preset,
                        material=job_material.material,
                        quantity=job_material.quantity
                    ))
                
                PresetItem.objects.bulk_create(items_to_create)
            
            messages.success(request, f"Шаблон '{preset_name}' успішно збережено.")
        else:
            messages.error(request, "Помилка: Введіть назву для шаблону!")
            
    return redirect('main:add_materials_step2', job_pk=job.pk)


def delete_preset(request, job_pk, preset_pk):
    """Видаляє шаблон з бази даних"""
    preset = get_object_or_404(JobPreset, pk=preset_pk)
    preset_name = preset.name
    preset.delete()
    
    messages.warning(request, f"Шаблон '{preset_name}' видалено.")
    return redirect('main:add_materials_step2', job_pk=job_pk)


# # main/views.py

# from django.shortcuts import get_object_or_404, redirect, render
# from django.contrib import messages
# from main.forms import ServiceJobForm
# from main.models import ServiceJob, JobMaterial, Order
# from preset.models import JobPreset, PresetItem  






# # ...

# def create_job_from_preset(request, order_pk, preset_pk):
#     """Створює повноцінну роботу з матеріалами на основі шаблону"""
#     order = get_object_or_404(Order, pk=order_pk)
#     preset = get_object_or_404(JobPreset, pk=preset_pk)

#     # 1. Створюємо РОБОТУ (Step 1 автоматом)
#     # Назву і ціну беремо з пресету
#     new_job = ServiceJob.objects.create(
#         order=order,
#         name=preset.name,
#         work_price=preset.work_price
#     )

#     # 2. Наповнюємо МАТЕРІАЛАМИ (Step 2 автоматом)
#     count = 0
#     for item in preset.items.all():
#         JobMaterial.objects.create(
#             job=new_job,
#             material=item.material,
#             quantity=item.quantity
#         )
#         count += 1

#     messages.success(request, f"Створено роботу '{new_job.name}' та додано {count} матеріалів.")
    
#     # 3. Перекидаємо користувача одразу на Крок 2 (щоб він міг щось підправити)
#     # Або можна на order_detail, якщо ти впевнений у шаблонах на 100%
#     return redirect('main:add_materials_step2', job_pk=new_job.pk)



# # 2. Функція застосування (Дія кнопки)
# def apply_preset(request, job_pk, preset_pk):
#     job = get_object_or_404(ServiceJob, pk=job_pk)
#     preset = get_object_or_404(JobPreset, pk=preset_pk)

#     count = 0
#     # Біжимо по пунктах шаблону і створюємо реальні витрати
#     for item in preset.items.all():
#         JobMaterial.objects.create(
#             job=job,
#             material=item.material,
#             quantity=item.quantity
#         )
#         count += 1
    
#     messages.success(request, f"Додано {count} поз. з шаблону '{preset.name}'")
#     return redirect('main:add_materials_step2', job_pk=job.pk)




# def save_preset_from_job(request, job_pk):
#     """Створює новий шаблон на основі матеріалів поточної роботи"""
#     job = get_object_or_404(ServiceJob, pk=job_pk)
    
#     if request.method == 'POST':
#         preset_name = request.POST.get('preset_name')
#         if preset_name:
#             # Зберігаємо не тільки ім'я, а й ціну роботи!
#             new_preset = JobPreset.objects.create(
#                 name=preset_name,
#                 work_price=job.work_price 
#             )
#             # 2. Копіюємо матеріали з роботи в шаблон
#             count = 0
#             for job_material in job.materials_used.all():
#                 PresetItem.objects.create(
#                     preset=new_preset,
#                     material=job_material.material,
#                     quantity=job_material.quantity
#                 )
#                 count += 1
            
#             messages.success(request, f"Шаблон '{preset_name}' створено ({count} позицій).")
#         else:
#             messages.error(request, "Введіть назву для шаблону!")
            
#     return redirect('main:add_materials_step2', job_pk=job.pk)

# def delete_preset(request, job_pk, preset_pk):
#     """Видаляє шаблон"""
#     preset = get_object_or_404(JobPreset, pk=preset_pk)
#     name = preset.name
#     preset.delete()
#     messages.warning(request, f"Шаблон '{name}' видалено.")
    
#     return redirect('main:add_materials_step2', job_pk=job_pk)