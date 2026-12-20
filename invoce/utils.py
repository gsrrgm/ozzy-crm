# invoce/utils.py (або твій файл з утилітами)
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import Client, Car, Order
from .validators import (
    normalize_license_plate,
    normalize_vin,
    validate_license_plate,
    validate_vin,
)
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

    errors = {}
    license_plate = normalize_license_plate(post_data.get("license_plate"))
    try:
        license_plate = validate_license_plate(license_plate)
    except ValidationError as exc:
        errors["license_plate"] = exc.messages

    raw_vin = normalize_vin(post_data.get("vin"))
    vin = None
    if raw_vin:
        try:
            vin = validate_vin(raw_vin)
        except ValidationError as exc:
            errors["vin"] = exc.messages

    if errors:
        raise ValidationError(errors)

    brand = (post_data.get("brand") or "").strip()
    model = (post_data.get("model") or "").strip()
    engine_volume = (post_data.get("engine_volume") or "").strip() or None
    color = (post_data.get("color") or "").strip() or None
    raw_year = (post_data.get("year") or "").strip()
    year = None
    if raw_year:
        try:
            year = int(raw_year)
            if year < 1900 or year > 2100:
                raise ValueError
        except ValueError as exc:
            raise ValidationError({"year": ["Вкажіть коректний рік випуску (напр. 2020)."]}) from exc

    description = (post_data.get("description") or "").strip()

    with transaction.atomic():
        client, _ = Client.objects.get_or_create(
            phone=phone, defaults={"first_name": first_name, "last_name": last_name}
        )

        car_defaults = {
            "brand": brand,
            "model": model,
            "owner": client,
            "car_class": car_class_obj,
        }
        if year is not None:
            car_defaults["year"] = year
        if engine_volume:
            car_defaults["engine_volume"] = engine_volume
        if color:
            car_defaults["color"] = color
        if vin:
            conflict = Car.objects.filter(vin=vin).exclude(license_plate=license_plate).first()
            if conflict is not None:
                raise ValidationError(
                    {"vin": [f"Цей VIN-код уже закріплений за авто {conflict.license_plate}."]}
                )
            car_defaults["vin"] = vin

        car, _ = Car.objects.update_or_create(
            license_plate=license_plate,
            defaults=car_defaults,
        )

        order = Order.objects.create(
            client=client, car=car, description=description, status="pending", stage="new"
        )

    return order