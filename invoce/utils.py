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


def _parse_order_payload(post_data, is_edit=False):
    """Валідує та нормалізує дані клієнта, авто й наряду з POST-запиту."""
    car_class_id = post_data.get("car_class")
    car_class_obj = (
        CarClass.objects.filter(id=car_class_id).first() if car_class_id else None
    )

    first_name = (post_data.get("first_name") or "").strip()
    last_name = (post_data.get("last_name") or "").strip()
    phone = (post_data.get("phone") or "").strip()

    errors = {}
    if is_edit and not phone:
        errors["phone"] = ["Вкажіть номер телефону клієнта."]

    raw_vin = normalize_vin(post_data.get("vin"))
    vin = None
    if raw_vin:
        try:
            vin = validate_vin(raw_vin)
        except ValidationError as exc:
            errors["vin"] = exc.messages

    raw_plate = post_data.get("license_plate")
    license_plate = None
    try:
        license_plate = validate_license_plate(raw_plate, allow_no_plate=bool(raw_vin))
    except ValidationError as exc:
        errors["license_plate"] = exc.messages

    raw_year = (post_data.get("year") or "").strip()
    year = None
    if raw_year:
        try:
            year = int(raw_year)
            if year < 1900 or year > 2100:
                raise ValueError
        except ValueError:
            errors["year"] = ["Вкажіть коректний рік випуску (напр. 2020)."]

    valid_statuses = dict(Order.STATUS_CHOICES)
    status = (post_data.get("status") or "").strip()
    if is_edit or status:
        if status not in valid_statuses:
            errors["status"] = ["Оберіть коректний статус наряду."]
    else:
        status = "pending"

    valid_stages = dict(Order.STAGE_CHOICES)
    stage = (post_data.get("stage") or "").strip()
    if is_edit or stage:
        if stage not in valid_stages:
            errors["stage"] = ["Оберіть коректний етап робіт."]
    else:
        stage = "new"

    if errors:
        raise ValidationError(errors)

    return {
        "car_class_obj": car_class_obj,
        "first_name": first_name,
        "last_name": last_name,
        "phone": phone,
        "license_plate": license_plate,
        "vin": vin,
        "brand": (post_data.get("brand") or "").strip(),
        "model": (post_data.get("model") or "").strip(),
        "year": year,
        "engine_volume": (post_data.get("engine_volume") or "").strip() or None,
        "color": (post_data.get("color") or "").strip() or None,
        "description": (post_data.get("description") or "").strip(),
        "status": status,
        "stage": stage,
    }


def create_order_with_client_and_car(post_data):
    """Створює клієнта, авто та наряд-замовлення в одній транзакції."""
    payload = _parse_order_payload(post_data, is_edit=False)

    with transaction.atomic():
        client, _ = Client.objects.get_or_create(
            phone=payload["phone"],
            defaults={
                "first_name": payload["first_name"],
                "last_name": payload["last_name"],
            },
        )

        car_by_vin = Car.objects.filter(vin=payload["vin"]).first() if payload["vin"] else None
        car_by_plate = (
            Car.objects.filter(license_plate=payload["license_plate"]).first()
            if payload["license_plate"]
            else None
        )

        if car_by_vin is not None:
            if car_by_plate is not None and car_by_plate.pk != car_by_vin.pk:
                raise ValidationError(
                    {
                        "license_plate": [
                            f"Держномер {payload['license_plate']} уже закріплений за іншим авто "
                            f"({car_by_plate.brand} {car_by_plate.model})."
                        ]
                    }
                )
            car = car_by_vin
            updated_fields = []
            if payload["license_plate"] and not car.license_plate:
                car.license_plate = payload["license_plate"]
                updated_fields.append("license_plate")
            if payload["brand"] and not car.brand:
                car.brand = payload["brand"]
                updated_fields.append("brand")
            if payload["model"] and not car.model:
                car.model = payload["model"]
                updated_fields.append("model")
            if payload["year"] is not None and car.year is None:
                car.year = payload["year"]
                updated_fields.append("year")
            if payload["engine_volume"] and not car.engine_volume:
                car.engine_volume = payload["engine_volume"]
                updated_fields.append("engine_volume")
            if payload["color"] and not car.color:
                car.color = payload["color"]
                updated_fields.append("color")
            if payload["car_class_obj"] is not None and car.car_class_id is None:
                car.car_class = payload["car_class_obj"]
                updated_fields.append("car_class")
            if updated_fields:
                car.save(update_fields=updated_fields)
        elif car_by_plate is not None:
            if payload["vin"] and car_by_plate.vin and car_by_plate.vin != payload["vin"]:
                raise ValidationError(
                    {
                        "license_plate": [
                            f"Держномер {payload['license_plate']} уже закріплений за авто "
                            f"з іншим VIN ({car_by_plate.vin}). Для авто без номера вкажіть «БН»."
                        ]
                    }
                )
            if (
                payload["vin"]
                and not car_by_plate.vin
                and car_by_plate.brand
                and payload["brand"]
                and car_by_plate.brand.strip().lower() != payload["brand"].strip().lower()
            ):
                raise ValidationError(
                    {
                        "license_plate": [
                            f"Держномер {payload['license_plate']} уже закріплений за іншим авто "
                            f"({car_by_plate.brand} {car_by_plate.model}). Для авто без номера вкажіть «БН»."
                        ]
                    }
                )
            car = car_by_plate
            updated_fields = []
            if payload["vin"] and not car.vin:
                car.vin = payload["vin"]
                updated_fields.append("vin")
            if payload["year"] is not None and car.year is None:
                car.year = payload["year"]
                updated_fields.append("year")
            if payload["engine_volume"] and not car.engine_volume:
                car.engine_volume = payload["engine_volume"]
                updated_fields.append("engine_volume")
            if payload["color"] and not car.color:
                car.color = payload["color"]
                updated_fields.append("color")
            if payload["car_class_obj"] is not None and car.car_class_id is None:
                car.car_class = payload["car_class_obj"]
                updated_fields.append("car_class")
            if updated_fields:
                car.save(update_fields=updated_fields)
        else:
            car = Car.objects.create(
                license_plate=payload["license_plate"],
                vin=payload["vin"],
                brand=payload["brand"],
                model=payload["model"],
                year=payload["year"],
                engine_volume=payload["engine_volume"],
                color=payload["color"],
                car_class=payload["car_class_obj"],
                owner=client,
            )

        order = Order.objects.create(
            client=client,
            car=car,
            description=payload["description"],
            status=payload["status"],
            stage=payload["stage"],
        )

    return order


def update_order_with_client_and_car(order, post_data):
    """Оновлює дані клієнта, автомобіля та параметри існуючого наряду."""
    payload = _parse_order_payload(post_data, is_edit=True)

    with transaction.atomic():
        errors = {}
        phone_conflict = (
            Client.objects.filter(phone=payload["phone"])
            .exclude(pk=order.client_id)
            .first()
        )
        if phone_conflict is not None:
            errors["phone"] = [
                f"Телефон {payload['phone']} уже закріплений за клієнтом "
                f"{phone_conflict.first_name} {phone_conflict.last_name}."
            ]

        if payload["license_plate"]:
            plate_conflict = (
                Car.objects.filter(license_plate=payload["license_plate"])
                .exclude(pk=order.car_id)
                .first()
            )
            if plate_conflict is not None:
                errors["license_plate"] = [
                    f"Держномер {payload['license_plate']} уже закріплений за іншим авто."
                ]

        if payload["vin"]:
            vin_conflict = (
                Car.objects.filter(vin=payload["vin"])
                .exclude(pk=order.car_id)
                .first()
            )
            if vin_conflict is not None:
                errors["vin"] = [
                    f"Цей VIN-код уже закріплений за авто {vin_conflict.display_plate}."
                ]

        if errors:
            raise ValidationError(errors)

        client = order.client
        client.first_name = payload["first_name"]
        client.last_name = payload["last_name"]
        client.phone = payload["phone"]
        client.save()

        car = order.car
        car.license_plate = payload["license_plate"]
        car.vin = payload["vin"]
        car.brand = payload["brand"]
        car.model = payload["model"]
        car.year = payload["year"]
        car.engine_volume = payload["engine_volume"]
        car.color = payload["color"]
        car.car_class = payload["car_class_obj"]
        car.owner = client
        car.save()

        order.status = payload["status"]
        order.stage = payload["stage"]
        order.description = payload["description"]
        order.save()

    return order