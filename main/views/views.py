from django.shortcuts import render, redirect, get_object_or_404
from main.models import Order, ServiceJob, JobMaterial
from main.forms import ServiceJobForm, JobMaterialForm
from preset.models import JobPreset

# --- WIZARD КРОК 1: Створення роботи ---
def add_job_step1(request, pk):
    order = get_object_or_404(Order, pk=pk)
    
    if request.method == 'POST':
        form = ServiceJobForm(request.POST)
        if form.is_valid():
            # Створюємо роботу, але прив'язуємо до Ордера
            job = form.save(commit=False)
            job.order = order
            job.save()
            # Успіх! Перекидаємо на Крок 2 (використовуємо ID нової роботи)
            return redirect('main:add_materials_step2', job_pk=job.pk)
    else:
        form = ServiceJobForm()

    presets = JobPreset.objects.all()

    return render(request, 'main/wizard_step1.html', {'order': order, 'form': form, 'presets': presets})

# ------    delet job. -------

def delete_job(request, pk):
    # 1. Знаходимо роботу за її ID (pk приходить з URL кнопки видалення)
    job = get_object_or_404(ServiceJob, pk=pk)
    
    # 2. Запам'ятовуємо ID ордера, до якого вона належала
    # (бо після job.delete() ми вже не зможемо до нього достукатися)
    order_id = job.order.pk
    
    # 3. Видаляємо роботу (разом з матеріалами видалиться каскадно)
    job.delete()
    
    # 4. Повертаємось на сторінку ордера
    # У redirect ми передаємо ім'я url-шляху і параметр pk
    return redirect('main:order_detail', pk=order_id)





