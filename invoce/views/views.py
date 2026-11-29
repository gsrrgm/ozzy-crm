from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from directory.models import BodyElement, CarClass, Location, Operation, OperationModifier
from finance.utils import get_matrix_price
from invoce.models import Car, Client, Order, OrderOperation
from finance.utils import calculate_order_jobs


def index(request):
    car_classes = CarClass.objects.all()

    if request.method == "POST":
        car_class_id = request.POST.get("car_class")
        car_class_obj = CarClass.objects.get(id=car_class_id) if car_class_id else None

        first_name = request.POST.get("first_name")
        last_name = request.POST.get("last_name")
        phone = request.POST.get("phone")

        license_plate = request.POST.get("license_plate")
        brand = request.POST.get("brand")
        model = request.POST.get("model")
        description = request.POST.get("description")

        with transaction.atomic():
            client, created = Client.objects.get_or_create(
                phone=phone, defaults={"first_name": first_name, "last_name": last_name}
            )

            car, _ = Car.objects.update_or_create(
                license_plate=license_plate,
                defaults={"brand": brand, "model": model, "owner": client, "car_class": car_class_obj},
            )

            order = Order.objects.create(
                client=client, car=car, description=description, status="pending", stage="new"
            )

        return redirect("invoce:invoce_detail", pk=order.pk)

    context = {"car_classes": car_classes}
    return render(request, "invoce/index.html", context)


def invoce_detail(request, pk):
    order = get_object_or_404(Order, pk=pk)

    # Вся важка логіка і цикл тепер сховані в утиліті finance/utils.py
    jobs_with_prices, total_sum = calculate_order_jobs(order)

    context = {
        "order": order,
        "jobs_with_prices": jobs_with_prices,
        "total_sum": total_sum,
        "status_choices": Order.STATUS_CHOICES,
        "stage_choices": Order.STAGE_CHOICES,
    }
    return render(request, "invoce/invoce_detail.html", context)


def invoce_list(request):
    orders = Order.objects.all()
    context = {"orders": orders}
    return render(request, "invoce/invoce_list.html", context)


# --- НОВІ В'ЮХИ ДЛЯ КНОПОК-ЧЕКБОКСІВ ---


def select_parts_view(request, pk):
    """Крок 1: Вибір кузовних деталей по локаціях (блоках)"""
    order = get_object_or_404(Order, pk=pk)
    # Отримуємо локації разом із деталями, які до них прив'язані
    locations = Location.objects.prefetch_related("bodyelement_set").all()

    if request.method == "POST":
        selected_part_ids = request.POST.getlist("parts")
        if not selected_part_ids:
            return redirect("invoce:select_parts", pk=order.pk)

        parts_str = ",".join(selected_part_ids)
        # Перенаправляємо на крок 2, передаючи вибрані ID через GET-параметр
        return redirect(f"/invoce/{order.pk}/add-works/?parts={parts_str}")

    context = {"order": order, "locations": locations}
    return render(request, "invoce/select_parts.html", context)


def select_works_view(request, pk):
    """Крок 2: Вибір робіт, які застосуються до всього списку обраних деталей"""
    order = get_object_or_404(Order, pk=pk)
    
    # Ловимо ID деталей з GET-параметра або з hidden-поля
    parts_param = request.GET.get("parts", "") or request.POST.get("parts_hidden", "")
    part_ids = [int(p) for p in parts_param.split(",") if p.isdigit()]
    
    selected_parts = BodyElement.objects.filter(id__in=part_ids).select_related("location")
    
    # Всі доступні операції (роботи) з модифікаторами та категоріями
    operations = Operation.objects.select_related("category").prefetch_related("modifiers").all()

    if request.method == "POST":
        with transaction.atomic():
            # Проходимо по кожній деталі з нашого списку
            for body_element in selected_parts:
                location = body_element.location  
                
                # Шукаємо в POST-запиті відмічені роботи (наприклад, роботу з id = 3)
                for key, value in request.POST.items():
                    if key.startswith("work_"):
                        op_id = key.split("_")[1]
                        operation = Operation.objects.get(pk=op_id)

                        # Шукаємо модифікатор для цієї операції, якщо він був обраний
                        mod_key = f"mod_{op_id}"
                        modifier_id = request.POST.get(mod_key)
                        modifier = OperationModifier.objects.filter(pk=modifier_id).first() if modifier_id else None

                        # Створюємо запис у таблиці OrderOperation для кожної деталі зі списку
                        OrderOperation.objects.create(
                            order=order,
                            operation=operation,
                            modifier=modifier,
                            body_element=body_element,
                            location=location,
                        )

        return redirect("invoce:invoce_detail", pk=order.pk)

    context = {
        "order": order,
        "selected_parts": selected_parts,
        "operations": operations,
        "parts_param": parts_param,
    }
    return render(request, "invoce/select_works.html", context)


def delete_order_job(request, pk, job_id):
    """Видалення конкретного рядка роботи з наряду"""
    job = get_object_or_404(OrderOperation, pk=job_id, order_id=pk)
    job.delete()
    return redirect("invoce:invoce_detail", pk=pk)