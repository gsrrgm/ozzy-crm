# invoce/utils.py (або твій файл з утилітами)
from django.db import transaction
from .models import Client, Car, Order
from .validators import normalize_license_plate, validate_license_plate
from directory.models import CarClass


def create_order_with_client_and_car(post_data):
    """Створює клієнта, авто та наряд-замовлення в одній транзакції"""
    car_class_id = post_data.get("car_class")
    car_class_obj = (
        CarClass.objects.filter(id=car_class_id).first() if car_class_id else None
    )

    first_name = (post_data.get("first_name") or "").strip()
    last_name = (post_data.get("last_name") or "").strip()
    phone = (post_data.get("phone") or "").strip()

    license_plate = normalize_license_plate(post_data.get("license_plate"))
    validate_license_plate(license_plate)

    brand = (post_data.get("brand") or "").strip()
    model = (post_data.get("model") or "").strip()
    description = (post_data.get("description") or "").strip()

    with transaction.atomic():
        client, _ = Client.objects.get_or_create(
            phone=phone, defaults={"first_name": first_name, "last_name": last_name}
        )

        car, _ = Car.objects.update_or_create(
            license_plate=license_plate,
            defaults={
                "brand": brand,
                "model": model,
                "owner": client,
                "car_class": car_class_obj,
            },
        )

        order = Order.objects.create(
            client=client, car=car, description=description, status="pending", stage="new"
        )

    return order