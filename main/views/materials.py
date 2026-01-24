from django.http import HttpResponse
from django.shortcuts import render, get_object_or_404, redirect

from main.forms import JobMaterialForm
from main.models import ServiceJob, JobMaterial
from preset.models import JobPreset

# ==========================================
# 🎨 УПРАВЛІННЯ МАТЕРІАЛАМИ (МАЛЯРКА)
# ==========================================

def add_materials_step2(request, job_pk):
    """
    Сторінка деталізації роботи: додавання матеріалів та пресетів.
    (Раніше називалася Wizard Step 2)
    """
    job = get_object_or_404(ServiceJob, pk=job_pk)
    
    if request.method == 'POST':
        form = JobMaterialForm(request.POST) 
        if form.is_valid():
            material_item = form.save(commit=False)
            material_item.job = job 
            material_item.save()
            return redirect('main:add_materials_step2', job_pk=job.pk)
    else:
        form = JobMaterialForm()
    
    # Вибираємо вже додані матеріали (related_name='materials_used')
    added_materials = job.materials_used.select_related('material').all()
    presets = JobPreset.objects.all()

    return render(request, 'main/materials/add_materials_step2.html', {
        'job': job, 
        'form': form,
        'presets': presets, 
        'added_materials': added_materials
    })


def delete_material_step2(request, material_pk):
    """Видалення матеріалу з роботи"""
    material = get_object_or_404(JobMaterial, pk=material_pk)
    job_pk = material.job.pk # Запам'ятовуємо ID роботи, щоб повернутись назад
    material.delete()
    return redirect('main:add_materials_step2', job_pk=job_pk)


def update_material_quantity(request, pk):
    """
    AJAX/HTMX оновлення кількості матеріалу без перезавантаження сторінки
    """
    material = get_object_or_404(JobMaterial, pk=pk)
    
    if request.method == 'POST':
        new_quantity = request.POST.get('qty')
        
        if new_quantity:
            try:
                material.quantity = float(new_quantity)
                material.save()
                return HttpResponse("") # 200 OK
            except ValueError:
                pass # Якщо прийшло не число, ігноруємо
            
    return HttpResponse(status=400)




# from django.shortcuts import render, get_object_or_404, redirect
# from django.http import HttpResponse
# from main.forms import JobMaterialForm
# from main.models import ServiceJob, JobMaterial
# from preset.models import JobPreset


# def update_material_quantity(request, pk):
#     # Отримуємо конкретний запис матеріалу
#     material = get_object_or_404(JobMaterial, pk=pk)
    
#     if request.method == 'POST':
#         # Отримуємо нове число з input (ім'я поля 'qty')
#         new_quantity = request.POST.get('qty')
        
#         # Перевіряємо, чи там щось є
#         if new_quantity:
#             material.quantity = float(new_quantity)
#             material.save()
            
#             # Повертаємо пусту відповідь (200 OK), щоб HTMX заспокоївся
#             return HttpResponse("")
            
#     return HttpResponse(status=400)


# def add_materials_step2(request, job_pk):
#     job = get_object_or_404(ServiceJob, pk=job_pk)
    
#     if request.method == 'POST':
#         # Використовуємо JobMaterialForm, бо саме в ній є віджет пошуку
#         form = JobMaterialForm(request.POST) 
#         if form.is_valid():
#             material_item = form.save(commit=False)
#             material_item.job = job 
#             material_item.save()
#             return redirect('main:add_materials_step2', job_pk=job.pk)
#     else:
#         form = JobMaterialForm()
    
#     # ПЕРЕВІРКА RELATED_NAME:
#     # Зайди в models.py в модель JobMaterial. 
#     # Якщо там написано: job = models.ForeignKey(..., related_name='materials_used')
#     # То залишай так:
#     added_materials = job.materials_used.all().select_related('material') 
#     presets = JobPreset.objects.all()
#     # Якщо related_name немає, то пиши:
#     # added_materials = job.jobmaterial_set.all().select_related('material')

#     return render(request, 'main/wizard_step2.html', {
#         'job': job, 
#         'form': form,
#         'presets': presets, 
#         'added_materials': added_materials
#     })


# # --- WIZARD: Видалення помилкового матеріалу ---
# def delete_material_step2(request, material_pk):
#     material = get_object_or_404(JobMaterial, pk=material_pk)
#     job_pk = material.job.pk # Запам'ятовуємо, з якої роботи видаляємо
#     material.delete()
#     # Повертаємось назад на Крок 2
#     return redirect('main:add_materials_step2', job_pk=job_pk)

