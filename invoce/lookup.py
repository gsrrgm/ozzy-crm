import json
import os
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings

from .models import Car
from .validators import validate_license_plate

UPPERCASE_BRANDS = {
    "BMW",
    "BYD",
    "GAC",
    "GMC",
    "JAC",
    "JMC",
    "KIA",
    "LADA",
    "MG",
    "MINI",
    "SEAT",
    "UAZ",
    "VAZ",
    "VW",
    "ZAZ",
}


def _format_brand(raw_brand: str | None) -> str:
    value = (raw_brand or "").strip()
    if not value:
        return ""
    upper = value.upper()
    if upper in UPPERCASE_BRANDS or (len(value) <= 3 and value.isalpha()):
        return upper
    return value.title()


def _format_model(brand: str, raw_model: str | None) -> str:
    value = (raw_model or "").strip()
    if not value:
        return ""
    if brand and value.upper().startswith(brand.upper() + " "):
        value = value[len(brand) :].strip()
    if value.isupper() and len(value) > 3:
        return value.title()
    return value


def _extract_color(raw_color) -> str:
    if isinstance(raw_color, dict):
        return str(raw_color.get("ua") or raw_color.get("name") or "").strip()
    return str(raw_color or "").strip()


def _http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 5) -> tuple[int, dict | None]:
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        return exc.code, None


def _lookup_baza_gai(plate: str, api_key: str, timeout: int) -> dict | None:
    url = f"https://baza-gai.com.ua/nomer/{urllib.parse.quote(plate)}"
    status, data = _http_get_json(
        url,
        headers={
            "Accept": "application/json",
            "X-Api-Key": api_key,
            "User-Agent": "OzzyService/1.0",
        },
        timeout=timeout,
    )
    if status == 404 or not isinstance(data, dict):
        if status in (401, 403, 429) or status >= 500:
            raise RuntimeError(f"Baza-GAI HTTP {status}")
        return None

    brand = _format_brand(data.get("vendor") or data.get("brand") or data.get("make"))
    model = _format_model(brand, data.get("model") or data.get("model_name"))
    if not brand and not model:
        return None

    return {
        "found": True,
        "source": "baza_gai",
        "source_label": "Зовнішня база (Baza-GAI)",
        "license_plate": plate,
        "car": {
            "brand": brand,
            "model": model,
            "car_class_id": None,
            "year": data.get("model_year") or data.get("year"),
            "color": _extract_color(data.get("color")),
            "vin": (data.get("vin") or "").strip(),
        },
        "client": None,
    }


def _lookup_opendatabot(plate: str, api_key: str, timeout: int) -> dict | None:
    base_url = getattr(
        settings,
        "OPENDATABOT_TRANSPORT_URL",
        "https://opendatabot.com/api/v3/public/transport",
    )
    query = urllib.parse.urlencode({"number": plate, "apiKey": api_key})
    status, data = _http_get_json(
        f"{base_url}?{query}",
        headers={
            "Accept": "application/json",
            "User-Agent": "OzzyService/1.0",
        },
        timeout=timeout,
    )
    if status == 404 or not isinstance(data, dict):
        if status in (401, 403, 429) or status >= 500:
            raise RuntimeError(f"Opendatabot HTTP {status}")
        return None

    payload = data.get("data") if isinstance(data.get("data"), dict) else data
    vehicle = payload.get("vehicle") if isinstance(payload.get("vehicle"), dict) else payload

    brand = _format_brand(vehicle.get("brand") or vehicle.get("vendor") or vehicle.get("make"))
    model = _format_model(brand, vehicle.get("model"))
    if not brand and not model:
        return None

    return {
        "found": True,
        "source": "opendatabot",
        "source_label": "Зовнішня база (Opendatabot)",
        "license_plate": plate,
        "car": {
            "brand": brand,
            "model": model,
            "car_class_id": None,
            "year": vehicle.get("year"),
            "color": _extract_color(vehicle.get("color")),
            "vin": (vehicle.get("vin") or "").strip(),
        },
        "client": None,
    }


def lookup_car_by_plate(raw_plate: str | None) -> dict:
    """Шукає дані автомобіля та власника за держномером: спершу в базі СТО, далі через зовнішній API."""
    plate = validate_license_plate(raw_plate)

    local_car = (
        Car.objects.select_related("owner", "car_class")
        .filter(license_plate=plate)
        .first()
    )
    if local_car is not None:
        client_data = None
        if local_car.owner is not None:
            client_data = {
                "first_name": local_car.owner.first_name,
                "last_name": local_car.owner.last_name,
                "phone": local_car.owner.phone,
            }
        return {
            "found": True,
            "source": "local_db",
            "source_label": "Локальна база СТО",
            "license_plate": local_car.license_plate,
            "car": {
                "brand": local_car.brand,
                "model": local_car.model,
                "car_class_id": local_car.car_class_id,
                "year": local_car.year,
                "color": local_car.color or "",
                "vin": local_car.vin or "",
            },
            "client": client_data,
        }

    timeout = int(getattr(settings, "CAR_LOOKUP_TIMEOUT", os.getenv("CAR_LOOKUP_TIMEOUT", "5")))
    baza_key = (getattr(settings, "BAZA_GAI_API_KEY", "") or os.getenv("BAZA_GAI_API_KEY", "")).strip()
    opendata_key = (getattr(settings, "OPENDATABOT_API_KEY", "") or os.getenv("OPENDATABOT_API_KEY", "")).strip()

    external_errors = []
    external_configured = bool(baza_key or opendata_key)

    if baza_key:
        try:
            result = _lookup_baza_gai(plate, baza_key, timeout)
            if result is not None:
                return result
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, RuntimeError) as exc:
            external_errors.append(str(exc))

    if opendata_key:
        try:
            result = _lookup_opendatabot(plate, opendata_key, timeout)
            if result is not None:
                return result
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, RuntimeError) as exc:
            external_errors.append(str(exc))

    if not external_configured:
        source_label = "Не знайдено в базі СТО (зовнішній API не підключено)"
    elif external_errors:
        source_label = "Не знайдено в базі СТО (зовнішній API тимчасово недоступний)"
    else:
        source_label = "Авто не знайдено в базі СТО та зовнішньому реєстрі"

    return {
        "found": False,
        "source": "not_found",
        "source_label": source_label,
        "external_configured": external_configured,
        "external_error": "; ".join(external_errors) if external_errors else "",
        "license_plate": plate,
        "car": None,
        "client": None,
    }
