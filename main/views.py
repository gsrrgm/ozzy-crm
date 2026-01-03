from django.shortcuts import render, redirect, get_object_or_404
from .models import Order, Detail
from storage.models import Material
from .forms import OrderForm, DetailForm, ResourceFormSet, MaterialPreset, MaterialPresetForm, PresetItemFormSet

# ------ I N D E X --------
def index(request):
    # Оптимізація: завантажуємо все дерево зв'язків
    # details -> consumables (це related_name моделі ResourceUsage) -> material (зі storage)
    orders = Order.objects.prefetch_related(
        'details__consumables__material__brand'
    ).all().order_by('-created_at')

    return render(request, 'index.html', {'orders': orders})





# 1. Створити нову картку авто
def create_order(request):
    if request.method == 'POST':
        form = OrderForm(request.POST)
        if form.is_valid():
            order = form.save()
            return redirect('main:order_detail', pk=order.pk)
    else:
        form = OrderForm()
    return render(request, 'create_order.html', {'form': form})


# ----- O R D E R  D E T A I L ------

def order_detail(request, pk):
    order = get_object_or_404(
        Order.objects.prefetch_related('details__consumables__material__brand'), 
        pk=pk
    )
    return render(request, 'order_detail.html', {'order': order})

# ---- ADD DETAIL TO ORDER -----

def add_detail_to_order(request, pk):
    order = get_object_or_404(Order, pk=pk)
    preset_id = request.GET.get('preset_id')
    
    if request.method == 'POST':
        form = DetailForm(request.POST)
        formset = ResourceFormSet(request.POST)
        
        if form.is_valid() and formset.is_valid():
            detail = form.save(commit=False)
            detail.order = order
            detail.save()
            
            # Зберігаємо ResourceUsage (ваші витратні матеріали)
            instances = formset.save(commit=False)
            for instance in instances:
                if instance.quantity and instance.quantity > 0:
                    instance.detail = detail
                    # Django знає, що це матеріал зі storage
                    instance.save()
            
            return redirect('main:order_detail', pk=order.pk)
    else:
        initial_detail = {}
        initial_resources = []
        
        if preset_id:
            preset = get_object_or_404(MaterialPreset, id=preset_id)
            initial_detail = {
                'name': preset.detail_name,
                'work_price': preset.work_price
            }
            # PresetItem також тепер посилається на Material зі storage
            for item in preset.items.all():
                initial_resources.append({
                    'material': item.material, 
                    'quantity': item.quantity
                })
        
        form = DetailForm(initial=initial_detail)
        formset = ResourceFormSet(initial=initial_resources)
        
        if initial_resources:
            formset.extra = len(initial_resources) + 1
        else:
            formset.extra = 1

    presets = MaterialPreset.objects.all()
    return render(request, 'add_detail.html', {
        'form': form, 
        'formset': formset, 
        'order': order, 
        'presets': presets
    })



# ФУНКЦІЯ РЕДАГУВАННЯ ДЕТАЛІ
def edit_detail(request, pk):
    # Отримуємо деталь, яку редагуємо
    detail = get_object_or_404(Detail, pk=pk)
    order = detail.order
    
    if request.method == 'POST':
        form = DetailForm(request.POST, instance=detail)
        # formset заповнюється даними POST і прив'язується до конкретної деталі (instance)
        formset = ResourceFormSet(request.POST, instance=detail)
        
        if form.is_valid() and formset.is_valid():
            form.save()
            
            # Зберігаємо матеріали (використовуємо commit=False для фільтрації пустих)
            instances = formset.save(commit=False)
            
            # Видаляємо матеріали, які були позначені для видалення (галочка DELETE)
            for obj in formset.deleted_objects:
                obj.delete()
                
            # Зберігаємо тільки ті, де вказана кількість
            for instance in instances:
                if instance.quantity and instance.quantity > 0:
                    instance.detail = detail
                    instance.save()
            
            return redirect('main:order_detail', pk=order.pk)
    else:
        # Для GET запиту показуємо форму з існуючими даними деталі
        form = DetailForm(instance=detail)
        formset = ResourceFormSet(instance=detail)

    return render(request, 'add_detail.html', {
        'form': form,
        'formset': formset,
        'order': order,
        'detail': detail,
        'is_edit': True  # Мітка для шаблону, що це редагування
    })

# ФУНКЦІЯ ВИДАЛЕННЯ ДЕТАЛІ
def delete_detail(request, pk):
    detail = get_object_or_404(Detail, pk=pk)
    order_id = detail.order.pk  # Запам'ятовуємо ID замовлення
    
    detail.delete()  # Видаляємо деталь
    
    # Повертаємося на сторінку деталей замовлення
    return redirect('main:order_detail', pk=order_id)





# ------ П Р Е С С Е Т И -------

# Список усіх пресетів
def manage_presets(request):
    presets = MaterialPreset.objects.all()
    # Отримуємо ID замовлення з посилання (якщо воно там є)
    from_order = request.GET.get('from_order') 
    
    return render(request, 'manage_presets.html', {
        'presets': presets,
        'from_order': from_order  # Передаємо в шаблон
    })

# Створення або редагування пресета
def edit_preset(request, pk=None):
    if pk:
        preset = get_object_or_404(MaterialPreset, pk=pk)
    else:
        preset = MaterialPreset()

    if request.method == 'POST':
        form = MaterialPresetForm(request.POST, instance=preset)
        formset = PresetItemFormSet(request.POST, instance=preset)
        if form.is_valid() and formset.is_valid():
            form.save()
            formset.save()
            return redirect('main:manage_presets')
    else:
        form = MaterialPresetForm(instance=preset)
        formset = PresetItemFormSet(instance=preset)

    return render(request, 'edit_preset.html', {
        'form': form,
        'formset': formset,
        'preset': preset
    })

# Видалення пресета
def delete_preset(request, pk):
    preset = get_object_or_404(MaterialPreset, pk=pk)
    preset.delete()
    return redirect('main:manage_presets')