
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404

from main.models import LaborCatalog, Order, ServiceJob, SparePart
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



def add_job_from_catalog(request, pk):
    """
    Універсальна функція додавання робіт через Каталог (Прайс).
    Працює для Арматурки, Малярки та Рихтування.
    """
    order = get_object_or_404(Order, pk=pk)
    
    def report_status(obj_name, created):
        if created:
            messages.success(request, f"✅ Додано: {obj_name}")
        else:
            messages.warning(request, f"⚠️ {obj_name} вже є в плані робіт (ціну оновлено).")
   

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
        if category == 'defect':
            # 0. Дефектовка
            if defect:
                name_job = f'дефектовка {part_name_input}'
                _, created = ServiceJob.objects.get_or_create(
                    order=order, category='defect', name=name_job,
                    defaults={'work_price': p_defect}
                )
                report_status(name_job, created)
            # 1. АРМАТУРКА (Зняти / Поставити)
            if do_ri:
                name_job = f"З/В {part_name_input}"
                _, created = ServiceJob.objects.update_or_create(
                    order=order, category='assembly', name=name_job,
                    defaults={'work_price': p_ri}
                )
                report_status(name_job, created) # 🔥 Використовуємо наш helper

            # 2. АРМАТУРКА (Розібрати / Зібрати)
            if do_da:
                name_job = f"Р/З {part_name_input}"
                _, created = ServiceJob.objects.update_or_create(
                    order=order, category='assembly', name=name_job,
                    defaults={'work_price': p_da}
                )
                report_status(name_job, created)

            # 3. ВИБІР ДІЇ (ЗАМІНА / РЕМОНТ)
            paint_price = p_paint

            if action_type == 'replace':
                # Склад: Запчастина
                name_part = f"{part_name_input} (Заміна)"
                _, created = SparePart.objects.get_or_create(
                    order=order, name=name_part, status='need',
                    defaults={'quantity': 1}
                )
                if created: messages.info(request, f"📦 Додано в список покупок: {name_part}")
                
                # Для нової деталі ціна фарбування може бути іншою
                if p_paint_new > 0: paint_price = p_paint_new

            elif action_type == 'repair':
                # Кузов: Рихтування
                name_job = f"Рихтування: {part_name_input}"
                _, created = ServiceJob.objects.update_or_create(
                    order=order, category='bodywork', name=name_job,
                    defaults={'work_price': p_repair}
                )
                report_status(name_job, created)

            # 4. МАЛЯРКА (Фарбування)
            if needs_painting:
                name_job = f"Фарбування: {part_name_input}"
                _, created = ServiceJob.objects.update_or_create(
                    order=order, category='painting', name=name_job,
                    defaults={'work_price': paint_price}
                )
                report_status(name_job, created)
                        
        elif category == 'assembly':
            if do_ri:
                    job, created = ServiceJob.objects.get_or_create(
                        order=order, 
                        category='assembly', 
                        name=part_name_input, 
                        work_price=p_ri
                        )
                    report_status(name_job, created)

            if do_da:
                    job, created = ServiceJob.objects.get_or_create(
                        order=order, 
                        category='assembly', 
                        name=part_name_input, 
                        work_price=p_da
                        )
                    report_status(name_job, created)

        elif category == 'painting':
            job, created = ServiceJob.objects.get_or_create(
                order=order, 
                category='painting', 
                name=part_name_input, 
                work_price=p_paint
            )
            report_status(name_job, created)

        elif category == 'bodywork':
            djob, created = ServiceJob.objects.get_or_create(
                order=order, 
                category='bodywork', 
                name=part_name_input, 
                work_price=p_repair
            )
            report_status(name_job, created)

        category_map = {
            'assembly': '#assembly',
            'bodywork': '#bodywork',
            'painting': '#painting',
            'parts': '#parts',
            'info': '#info',
            'defect': '#defect',
        }
        
        target_tab = category_map.get(category, '#info') 
        
        print(target_tab)
        return redirect(f'/order/{order.id}/{target_tab}')

    return redirect('main:order_detail', pk=pk)




