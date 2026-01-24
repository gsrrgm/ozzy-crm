
from django.shortcuts import render, redirect, get_object_or_404
from main.forms import ServiceJobForm
from main.models import LaborCatalog, Order, ServiceJob, SparePart
from preset.models import JobPreset

# ==========================================
# 🛠 УПРАВЛІННЯ РОБОТАМИ (JOBS)
# ==========================================




def delete_job(request, pk):
    """
    Видалення роботи.
    Повертає користувача на сторінку замовлення.
    """
    job = get_object_or_404(ServiceJob, pk=pk)
    order_id = job.order.pk # Запам'ятовуємо ID наряду перед видаленням
    
    category_map = {
        'assembly': '#assembly',
        'bodywork': '#bodywork',
        'painting': '#painting',
        'parts': '#parts',
        'info': '#info',
        'defect': '#defect',
    }

    target_tab = category_map.get(job.category, '#info')
    job.delete()
    
    return redirect(f'/order/{order_id}/{target_tab}')






# =========================================
#. universal add
#===========================================

def add_job_from_catalog(request, pk):
    """
    Універсальна функція додавання робіт через Каталог (Прайс).
    Працює для Арматурки, Малярки та Рихтування.
    """
    order = get_object_or_404(Order, pk=pk)
    if request.method == 'POST':
        # 1. Отримуємо вхідні дані
        category = request.POST.get('category') # 'assembly', 'painting', 'bodywork'

        part_name_input = request.POST.get('part_name')
        
    

        # 2. ШУКАЄМО В КАТАЛОЗІ (по базовій назві "Двері")
        item = LaborCatalog.objects.filter(name=part_name_input).first()
        
        # Витягуємо ціни (якщо немає в прайсі - буде 0)
        p_defect = item.price_defect if item else 0
        p_ri = item.price_ri if item else 0        # З/В
        p_da = item.price_da if item else 0        # Р/З
        p_paint = item.price_paint if item else 0  # Фарбування
        p_paint_new = item.price_paint_new if item else 0 # Фарбування (нова)
        p_repair = item.price_repair_min if item else 0   # Рихтування

        # ==========================================
        # 🟢 ЛОГІКА ДЛЯ АРМАТУРКИ (Складна)
        # ==========================================
        # if category == 'defect':
        defect = request.POST.get('defect')
        do_ri = request.POST.get('do_ri')
        do_da = request.POST.get('do_da')
        action_type = request.POST.get('action_type') # simple, replace, repair
        needs_painting = request.POST.get('needs_painting')

            # А) Роботи
        if defect:
                ServiceJob.objects.create(order=order, category='defect', name=part_name_input, work_price=p_defect)
        if do_ri:
                ServiceJob.objects.create(order=order, category='assembly', name=part_name_input, work_price=p_ri)
        if do_da:
                ServiceJob.objects.create(order=order, category='assembly', name=part_name_input, work_price=p_da)

            # Б) Дія (Заміна/Ремонт)
        paint_price = p_paint # Ціна за замовчуванням
            
        if action_type == 'replace':
            SparePart.objects.create(order=order, name=part_name_input, status='need', quantity=1)
            if p_paint_new > 0: paint_price = p_paint_new # Для нової дешевше
            
        elif action_type == 'repair':
                ServiceJob.objects.create(order=order, category='bodywork', name=part_name_input, work_price=p_repair)

        # В) Заявка на фарбування
        if needs_painting:
            ServiceJob.objects.create(order=order, category='painting', name=part_name_input, work_price=paint_price)

     # ==========================================
     # 🟡 ЛОГІКА ДЛЯ МАЛЯРКИ (Проста)
    # ==========================================
        elif category == 'painting':
            # Тут все простіше: просто створюємо фарбування з ціною з каталогу
            ServiceJob.objects.create(
                order=order, 
                category='painting', 
                name=part_name_input, 
                work_price=p_paint
            )

        # ==========================================
        # 🟠 ЛОГІКА ДЛЯ РИХТУВАННЯ (Проста)
        # ==========================================
        elif category == 'bodywork':
            ServiceJob.objects.create(
                order=order, 
                category='bodywork', 
                name=part_name_input, 
                work_price=p_repair
            )
        # ==========================================
        # 🚀 РЕДІРЕКТ (Повертаємось туди, звідки прийшли)
        # ==========================================
        category_map = {
            'assembly': '#assembly',
            'bodywork': '#bodywork',
            'painting': '#painting',
            'parts': '#parts',
            'info': '#info',
            'defect': '#defect',
        }
        
        target_tab = category_map.get(category, '#info') # За замовчуванням #info
        
        print(target_tab)
        return redirect(f'/order/{order.id}/{target_tab}')

    return redirect('main:order_detail', pk=pk)




# =========================================
#. add. defect.  temp. concept
#===========================================


# def add_defect_plus_complex_job(request, pk):
#     order = get_object_or_404(Order, pk=pk)

#     if request.method == 'POST':
#         part_name_input = request.POST.get('part_name')
        
#         # Опції з форми
#         defect = request.POST.get('defect')
#         do_ri = request.POST.get('do_ri')
#         do_da = request.POST.get('do_da')
#         action_type = request.POST.get('action_type') # simple, replace, repair
#         needs_painting = request.POST.get('needs_painting')

#         # 1. ШУКАЄМО В КАТАЛОЗІ
#         item = LaborCatalog.objects.filter(name=part_name_input).first()
        
#         # Якщо знайшли - беремо ціни, якщо ні - 0
#         p_defect = item.price_defect if item else 0
#         p_ri = item.price_ri if item else 0
#         p_da = item.price_da if item else 0
#         p_paint = item.price_paint if item else 0
#         p_paint_new = item.price_paint_new if item else 0
#         p_repair = item.price_repair_min if item else 0

#         # 2.1 Дефектовка
#         if defect: 
#             ServiceJob.objects.create(
#                 order=order, 
#                 category='defect', 
#                 name=part_name_input, 
#                 work_price=p_defect )

#         # 2. АРМАТУРКА
#         if do_ri:
#             ServiceJob.objects.create(order=order, category='assembly', name=f"З/В {part_name_input}", work_price=p_ri)
#         if do_da:
#             ServiceJob.objects.create(order=order, category='assembly', name=f"Р/З {part_name_input}", work_price=p_da)

#         # 3. ДІЯ (ЗАМІНА / РЕМОНТ)
#         if action_type == 'replace':
#             # Створюємо запчастину
#             SparePart.objects.create(order=order, name=part_name_input, status='need', quantity=1)
            
#             # Якщо заміна і треба фарбувати -> беремо ціну "Фарбування НОВОЇ деталі" (якщо вона заповнена)
#             paint_price_to_use = p_paint_new if p_paint_new > 0 else p_paint

#         elif action_type == 'repair':
#             # Створюємо рихтування
#             # Ціна буде мінімальна з каталогу, майстер потім змінить, якщо удар сильний
#             ServiceJob.objects.create(
#                 order=order, category='bodywork', 
#                 name={part_name_input}, 
#                 work_price=p_repair 
#             )
#             paint_price_to_use = p_paint # При ремонті фарбування повне

#         else: # simple (просто зняли поставили)
#             paint_price_to_use = p_paint

#         # 4. ФАРБУВАННЯ
#         if needs_painting:
#             ServiceJob.objects.create(
#                 order=order, category='painting',
#                 name=part_name_input,
#                 work_price=paint_price_to_use # 🔥 ТУТ ТЕПЕР АВТОМАТИЧНА ЦІНА
#             )

#         return redirect(f'/order/{order.pk}/#defect')

#     return redirect('main:order_detail', pk=pk)


#===============================================================
#.  Магічна функція для Арматурщика
#===============================================================



# def add_complex_job(request, pk):
#     order = get_object_or_404(Order, pk=pk)

#     if request.method == 'POST':
#         part_name_input = request.POST.get('part_name')
        
#         # Опції з форми
#         do_ri = request.POST.get('do_ri')
#         do_da = request.POST.get('do_da')
#         action_type = request.POST.get('action_type') # simple, replace, repair
#         needs_painting = request.POST.get('needs_painting')

#         # 1. ШУКАЄМО В КАТАЛОЗІ
#         item = LaborCatalog.objects.filter(name=part_name_input).first()
        
#         # Якщо знайшли - беремо ціни, якщо ні - 0
#         p_ri = item.price_ri if item else 0
#         p_da = item.price_da if item else 0
#         p_paint = item.price_paint if item else 0
#         p_paint_new = item.price_paint_new if item else 0
#         p_repair = item.price_repair_min if item else 0

#         # 2. АРМАТУРКА
#         if do_ri:
#             ServiceJob.objects.create(order=order, category='assembly', name=f"З/В {part_name_input}", work_price=p_ri)
#         if do_da:
#             ServiceJob.objects.create(order=order, category='assembly', name=f"Р/З {part_name_input}", work_price=p_da)

#         # 3. ДІЯ (ЗАМІНА / РЕМОНТ)
#         if action_type == 'replace':
#             # Створюємо запчастину
#             SparePart.objects.create(order=order, name=part_name_input, status='need', quantity=1)
            
#             # Якщо заміна і треба фарбувати -> беремо ціну "Фарбування НОВОЇ деталі" (якщо вона заповнена)
#             paint_price_to_use = p_paint_new if p_paint_new > 0 else p_paint

#         elif action_type == 'repair':
#             # Створюємо рихтування
#             # Ціна буде мінімальна з каталогу, майстер потім змінить, якщо удар сильний
#             ServiceJob.objects.create(
#                 order=order, category='bodywork', 
#                 name={part_name_input}, 
#                 work_price=p_repair 
#             )
#             paint_price_to_use = p_paint # При ремонті фарбування повне

#         else: # simple (просто зняли поставили)
#             paint_price_to_use = p_paint

#         # 4. ФАРБУВАННЯ
#         if needs_painting:
#             ServiceJob.objects.create(
#                 order=order, category='painting',
#                 name=part_name_input,
#                 work_price=paint_price_to_use # 🔥 ТУТ ТЕПЕР АВТОМАТИЧНА ЦІНА
#             )

#         return redirect(f'/order/{order.pk}/#assembly')

#     return redirect('main:order_detail', pk=pk)




