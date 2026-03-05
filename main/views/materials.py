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
