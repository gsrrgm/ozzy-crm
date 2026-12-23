import json
import os
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings

from directory.models import CarClass
from .models import Car
from .validators import is_no_plate_value, validate_license_plate, validate_vin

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

WMI_BRAND_MAP = {
    # VAG / Germany / Czech / Spain
    "WVW": "Volkswagen",
    "WV1": "Volkswagen",
    "WV2": "Volkswagen",
    "3VW": "Volkswagen",
    "1VW": "Volkswagen",
    "WAU": "Audi",
    "WUA": "Audi",
    "TRU": "Audi",
    "TMB": "Skoda",
    "TMP": "Skoda",
    "VSS": "Seat",
    "WP0": "Porsche",
    "WP1": "Porsche",
    # BMW / Mini / Mercedes / Opel
    "WBA": "BMW",
    "WBS": "BMW",
    "WBY": "BMW",
    "WBX": "BMW",
    "4US": "BMW",
    "5UX": "BMW",
    "WMW": "MINI",
    "WDB": "Mercedes-Benz",
    "WDD": "Mercedes-Benz",
    "WDC": "Mercedes-Benz",
    "W1K": "Mercedes-Benz",
    "W1N": "Mercedes-Benz",
    "WDF": "Mercedes-Benz",
    "4JG": "Mercedes-Benz",
    "W0L": "Opel",
    "W0V": "Opel",
    # France / Italy / Sweden / UK / Romania
    "VF1": "Renault",
    "VF3": "Peugeot",
    "VF7": "Citroen",
    "VR7": "Citroen",
    "VR3": "Peugeot",
    "UU1": "Dacia",
    "ZFA": "Fiat",
    "ZAR": "Alfa Romeo",
    "ZLA": "Lancia",
    "YV1": "Volvo",
    "YV4": "Volvo",
    "SAL": "Land Rover",
    "SAJ": "Jaguar",
    # Ford
    "WF0": "Ford",
    "1FA": "Ford",
    "1FT": "Ford",
    "1FM": "Ford",
    "3FA": "Ford",
    # Japan
    "JTD": "Toyota",
    "JTE": "Toyota",
    "JTM": "Toyota",
    "JTJ": "Lexus",
    "JTH": "Lexus",
    "SB1": "Toyota",
    "NMT": "Toyota",
    "4T1": "Toyota",
    "5TD": "Toyota",
    "JMZ": "Mazda",
    "JM1": "Mazda",
    "3MZ": "Mazda",
    "JHM": "Honda",
    "SHH": "Honda",
    "1HG": "Honda",
    "2HG": "Honda",
    "5J6": "Honda",
    "JN1": "Nissan",
    "SJN": "Nissan",
    "1N4": "Nissan",
    "5N1": "Nissan",
    "JMB": "Mitsubishi",
    "JA3": "Mitsubishi",
    "JA4": "Mitsubishi",
    "JF1": "Subaru",
    "JF2": "Subaru",
    "JS2": "Suzuki",
    "TSM": "Suzuki",
    # Korea
    "KMH": "Hyundai",
    "TMA": "Hyundai",
    "5NM": "Hyundai",
    "KNA": "Kia",
    "KNC": "Kia",
    "KND": "Kia",
    "KNE": "Kia",
    "U5Y": "Kia",
    "U6Y": "Kia",
    # USA / EV / Other
    "5YJ": "Tesla",
    "7SA": "Tesla",
    "LRW": "Tesla",
    "XP7": "Tesla",
    "1G1": "Chevrolet",
    "KL1": "Chevrolet",
    "KLA": "Daewoo",
    "1C4": "Jeep",
    "1J4": "Jeep",
    "XTA": "Lada",
    "Y6D": "ZAZ",
}

VAG_MODEL_CODES = {
    # Volkswagen
    "Volkswagen": {
        "1J": "Golf IV",
        "1K": "Golf",
        "AU": "Golf",
        "CD": "Golf",
        "3B": "Passat",
        "3C": "Passat",
        "3G": "Passat",
        "5N": "Tiguan",
        "AD": "Tiguan",
        "7L": "Touareg",
        "7P": "Touareg",
        "CR": "Touareg",
        "1T": "Touran",
        "5T": "Touran",
        "2K": "Caddy",
        "6R": "Polo",
        "AW": "Polo",
        "16": "Jetta",
        "BU": "Jetta",
        "7H": "Transporter",
        "7E": "Transporter",
    },
    # Skoda
    "Skoda": {
        "1U": "Octavia",
        "1Z": "Octavia",
        "5E": "Octavia",
        "NX": "Octavia",
        "3U": "Superb",
        "3T": "Superb",
        "3V": "Superb",
        "6Y": "Fabia",
        "5J": "Fabia",
        "NJ": "Fabia",
        "PJ": "Fabia",
        "5L": "Yeti",
        "NS": "Kodiaq",
        "NU": "Karoq",
        "NW": "Scala",
        "NH": "Rapid",
    },
    # Audi
    "Audi": {
        "8P": "A3",
        "8V": "A3",
        "GY": "A3",
        "8E": "A4",
        "8K": "A4",
        "8W": "A4",
        "4F": "A6",
        "4G": "A6",
        "4A": "A6",
        "8R": "Q5",
        "FY": "Q5",
        "4L": "Q7",
        "4M": "Q7",
    },
    # Seat
    "Seat": {
        "1P": "Leon",
        "5F": "Leon",
        "KL": "Leon",
        "6J": "Ibiza",
        "KJ": "Ibiza",
    },
}

VIN_YEAR_MAP = {
    "1": 2001, "2": 2002, "3": 2003, "4": 2004, "5": 2005,
    "6": 2006, "7": 2007, "8": 2008, "9": 2009,
    "A": 2010, "B": 2011, "C": 2012, "D": 2013, "E": 2014,
    "F": 2015, "G": 2016, "H": 2017, "J": 2018, "K": 2019,
    "L": 2020, "M": 2021, "N": 2022, "P": 2023, "R": 2024,
    "S": 2025, "T": 2026,
    "V": 1997, "W": 1998, "X": 1999, "Y": 2000,
}


def _decode_vin_locally(vin: str) -> dict | None:
    """Декодує марку (WMI), базову модель (для поширених авто) та рік випуску (ISO 3779)."""
    wmi = vin[:3]
    brand = WMI_BRAND_MAP.get(wmi, "")
    if not brand:
        return None

    model = ""
    if brand in VAG_MODEL_CODES:
        model = VAG_MODEL_CODES[brand].get(vin[6:8], "")
    elif brand == "Mazda" and wmi == "JMZ":
        mazda_series = {"BK": "3", "BL": "3", "BM": "3", "BN": "3", "GG": "6", "GH": "6", "GJ": "6", "GL": "6", "KE": "CX-5", "KF": "CX-5", "ER": "CX-7"}
        model = mazda_series.get(vin[3:5], "")

    year = VIN_YEAR_MAP.get(vin[9])
    return {
        "brand": brand,
        "model": model,
        "year": year,
    }


def _format_brand(raw_brand: str | None) -> str:
    value = (raw_brand or "").strip()
    if not value or value.lower() in {"not applicable", "n/a", "none"}:
        return ""
    upper = value.upper()
    if upper in UPPERCASE_BRANDS or (len(value) <= 3 and value.isalpha()):
        return upper
    return value.title()


def _format_model(brand: str, raw_model: str | None) -> str:
    value = (raw_model or "").strip()
    if not value or value.lower() in {"not applicable", "n/a", "none"}:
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


def _format_engine_volume(liters=None, cc=None, fuel: str = "") -> str:
    for raw in (liters,):
        val_str = str(raw or "").strip().replace(",", ".")
        if val_str:
            try:
                num = float(val_str)
                if num > 0:
                    return f"{num:.1f} л"
            except ValueError:
                pass

    cc_str = str(cc or "").strip().replace(",", ".")
    if cc_str:
        try:
            cc_num = float(cc_str)
            if cc_num > 100:
                return f"{cc_num / 1000:.1f} л"
            if cc_num > 0:
                return f"{cc_num:.1f} л"
        except ValueError:
            pass

    fuel_low = (fuel or "").lower()
    if "electric" in fuel_low or "електро" in fuel_low:
        return "Електро"
    return ""


def _find_car_class_id(classes: list[CarClass], tokens: tuple[str, ...]) -> int | None:
    for cc in classes:
        haystack = f"{cc.name} {cc.descr or ''}".lower()
        if any(tok in haystack for tok in tokens):
            return cc.pk
    return None


def _guess_car_class_id(brand: str = "", model: str = "", body_class: str = "") -> int | None:
    classes = list(CarClass.objects.all())
    if not classes:
        return None

    m = f" {brand} {model} ".lower()
    b = (body_class or "").lower()

    large_suv_models = (
        " x5 ", " x6 ", " x7 ", " q7 ", " q8 ", " xc90 ", " land cruiser ",
        " prado ", " touareg ", " cayenne ", " gle ", " gls ", " gl ",
        " lx ", " gx ", " tahoe ", " suburban ", " escalade ", " transporter ",
        " multivan ", " caravelle ", " caddy ", " vito ", " sprinter ",
        " highlander ", " pilot ", " explorer ", " patrol ", " range rover ",
    )
    compact_suv_models = (
        " rav4 ", " cr-v ", " crv ", " sportage ", " tucson ", " tiguan ",
        " qashqai ", " x-trail ", " rogue ", " kuga ", " escape ", " cx-5 ",
        " cx-30 ", " cx-7 ", " cx-9 ", " xc40 ", " xc60 ", " q3 ", " q5 ",
        " x1 ", " x3 ", " duster ", " karoq ", " kodiaq ", " kamiq ",
        " forester ", " outlander ", " santa fe ", " sorento ", " kona ",
        " juke ", " mokka ", " captur ", " 3008 ", " 2008 ", " chr ", " c-hr ",
        " model y ", " model x ",
    )
    sport_models = (
        " 911 ", " mustang ", " camaro ", " corvette ", " gt-r ", " taycan ",
        " panamera ", " tt ", " z4 ", " supra ", " brz ",
    )
    small_models = (
        " matiz ", " spark ", " fiesta ", " polo ", " fabia ", " ibiza ",
        " clio ", " corsa ", " yaris ", " swift ", " rio ", " accent ",
        " i10 ", " i20 ", " 208 ", " c3 ", " aveo ", " lanos ", " micra ",
        " smart ", " up ", " citigo ", " picanto ", " jazz ", " fit ",
    )
    business_models = (
        " camry ", " accord ", " passat ", " superb ", " mazda 6 ", " 6 ",
        " sonata ", " k5 ", " optima ", " a6 ", " a7 ", " a8 ", " 5 series ",
        " 7 series ", " e-class ", " s-class ", " s90 ", " v90 ", " es ",
        " ls ", " gs ", " mondeo ", " fusion ", " talisman ", " insignia ",
        " model s ", " arteon ",
    )
    mid_models = (
        " civic ", " corolla ", " golf ", " octavia ", " jetta ", " mazda 3 ",
        " 3 ", " elantra ", " cerato ", " forte ", " a3 ", " a4 ", " 3 series ",
        " c-class ", " s60 ", " v60 ", " focus ", " megane ", " 308 ",
        " astra ", " cruze ", " lancer ", " scala ", " rapid ", " model 3 ",
    )

    if any(k in m for k in large_suv_models) or any(w in b for w in ("pickup", "van", "minivan", "позашляховик")):
        return _find_car_class_id(classes, ("suv large", "позашляховик"))
    if any(k in m for k in compact_suv_models) or any(w in b for w in ("suv", "sport utility", "crossover", "кросовер", "mpv")):
        return _find_car_class_id(classes, ("suv compact", "suv", "кросовер"))
    if any(k in m for k in sport_models) or any(w in b for w in ("coupe", "convertible", "roadster")):
        return _find_car_class_id(classes, ("sport", "exclusive"))
    if any(k in m for k in small_models):
        return _find_car_class_id(classes, ("a/b", "малий"))
    if any(k in m for k in business_models):
        return _find_car_class_id(classes, ("d/e", "бізнес"))
    if any(k in m for k in mid_models) or any(w in b for w in ("sedan", "wagon", "hatchback", "liftback")):
        return _find_car_class_id(classes, ("c", "середн"))
    return None


def _http_get_json(
    url: str, headers: dict[str, str] | None = None, timeout: int = 5
) -> tuple[int, dict | None]:
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        return exc.code, None


def _build_local_result(local_car: Car, matched_by: str) -> dict:
    client_data = None
    if local_car.owner is not None:
        client_data = {
            "first_name": local_car.owner.first_name,
            "last_name": local_car.owner.last_name,
            "phone": local_car.owner.phone,
        }
    return {
        "found": True,
        "matched_by": matched_by,
        "source": "local_db",
        "source_label": "Локальна база СТО",
        "license_plate": local_car.license_plate or "",
        "vin": local_car.vin or "",
        "car": {
            "brand": local_car.brand,
            "model": local_car.model,
            "car_class_id": local_car.car_class_id,
            "year": local_car.year,
            "engine_volume": local_car.engine_volume or "",
            "color": local_car.color or "",
            "vin": local_car.vin or "",
            "license_plate": local_car.license_plate or "",
        },
        "client": client_data,
    }


def _lookup_baza_gai(
    endpoint: str,
    identifier: str,
    api_key: str,
    timeout: int,
    matched_by: str,
    default_plate: str = "",
    default_vin: str = "",
) -> dict | None:
    url = f"https://baza-gai.com.ua/{endpoint}/{urllib.parse.quote(identifier)}"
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

    plate = (data.get("digits") or data.get("plate") or default_plate or "").strip().upper()
    vin = (data.get("vin") or default_vin or "").strip().upper()
    body = str(data.get("body") or data.get("kind") or "").strip()
    engine_volume = _format_engine_volume(
        liters=data.get("engine_volume"),
        cc=data.get("capacity"),
        fuel=str(data.get("fuel") or ""),
    )

    return {
        "found": True,
        "matched_by": matched_by,
        "source": "baza_gai",
        "source_label": "Зовнішня база (Baza-GAI)",
        "license_plate": plate,
        "vin": vin,
        "car": {
            "brand": brand,
            "model": model,
            "car_class_id": _guess_car_class_id(brand, model, body),
            "year": data.get("model_year") or data.get("year"),
            "engine_volume": engine_volume,
            "color": _extract_color(data.get("color")),
            "vin": vin,
            "license_plate": plate,
        },
        "client": None,
    }


def _lookup_opendatabot(
    param_name: str,
    identifier: str,
    api_key: str,
    timeout: int,
    matched_by: str,
    default_plate: str = "",
    default_vin: str = "",
) -> dict | None:
    base_url = getattr(
        settings,
        "OPENDATABOT_TRANSPORT_URL",
        "https://opendatabot.com/api/v3/public/transport",
    )
    query = urllib.parse.urlencode({param_name: identifier, "apiKey": api_key})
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

    plate = (vehicle.get("plate") or default_plate or "").strip().upper()
    vin = (vehicle.get("vin") or default_vin or "").strip().upper()
    body = str(vehicle.get("body") or vehicle.get("kind") or "").strip()
    engine_volume = _format_engine_volume(
        liters=vehicle.get("engine_volume"),
        cc=vehicle.get("capacity"),
        fuel=str(vehicle.get("fuel") or ""),
    )

    return {
        "found": True,
        "matched_by": matched_by,
        "source": "opendatabot",
        "source_label": "Зовнішня база (Opendatabot)",
        "license_plate": plate,
        "vin": vin,
        "car": {
            "brand": brand,
            "model": model,
            "car_class_id": _guess_car_class_id(brand, model, body),
            "year": vehicle.get("year"),
            "engine_volume": engine_volume,
            "color": _extract_color(vehicle.get("color")),
            "vin": vin,
            "license_plate": plate,
        },
        "client": None,
    }


def _lookup_nhtsa_vin(vin: str, timeout: int) -> dict | None:
    url = f"https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/{urllib.parse.quote(vin)}?format=json"
    status, data = _http_get_json(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "OzzyService/1.0",
        },
        timeout=timeout,
    )
    if status >= 400 or not isinstance(data, dict):
        if status >= 500 or status == 429:
            raise RuntimeError(f"NHTSA vPIC HTTP {status}")
        return None

    results = data.get("Results")
    if not isinstance(results, list) or not results or not isinstance(results[0], dict):
        return None

    row = results[0]
    brand = _format_brand(row.get("Make"))
    model = _format_model(brand, row.get("Model"))
    if not brand and not model:
        return None

    raw_year = str(row.get("ModelYear") or "").strip()
    year = int(raw_year) if raw_year.isdigit() else None

    local_guess = _decode_vin_locally(vin)
    if local_guess:
        if not brand:
            brand = local_guess["brand"]
        if not model and brand == local_guess["brand"]:
            model = local_guess["model"]
        if not year:
            year = local_guess["year"]

    if not brand and not model:
        return None

    engine_volume = _format_engine_volume(
        liters=row.get("DisplacementL"),
        cc=row.get("DisplacementCC"),
        fuel=str(row.get("FuelTypePrimary") or ""),
    )
    body_class = str(row.get("BodyClass") or row.get("VehicleType") or "")

    return {
        "found": True,
        "matched_by": "vin",
        "source": "nhtsa_vpic",
        "source_label": "Онлайн-база VIN (NHTSA vPIC)",
        "license_plate": "",
        "vin": vin,
        "car": {
            "brand": brand,
            "model": model,
            "car_class_id": _guess_car_class_id(brand, model, body_class),
            "year": year,
            "engine_volume": engine_volume,
            "color": "",
            "vin": vin,
            "license_plate": "",
        },
        "client": None,
    }


def _lookup_wmi_fallback(vin: str) -> dict | None:
    decoded = _decode_vin_locally(vin)
    if not decoded:
        return None
    brand = decoded["brand"]
    model = decoded["model"]
    return {
        "found": True,
        "matched_by": "vin",
        "source": "vin_wmi",
        "source_label": "База VIN-префіксів (WMI / ISO 3779)",
        "license_plate": "",
        "vin": vin,
        "car": {
            "brand": brand,
            "model": model,
            "car_class_id": _guess_car_class_id(brand, model, ""),
            "year": decoded["year"],
            "engine_volume": "",
            "color": "",
            "vin": vin,
            "license_plate": "",
        },
        "client": None,
    }


def _get_lookup_config() -> tuple[int, str, str, bool]:
    timeout = int(getattr(settings, "CAR_LOOKUP_TIMEOUT", os.getenv("CAR_LOOKUP_TIMEOUT", "5")))
    baza_key = (getattr(settings, "BAZA_GAI_API_KEY", "") or os.getenv("BAZA_GAI_API_KEY", "")).strip()
    opendata_key = (getattr(settings, "OPENDATABOT_API_KEY", "") or os.getenv("OPENDATABOT_API_KEY", "")).strip()
    nhtsa_enabled = bool(getattr(settings, "NHTSA_VIN_ENABLED", True))
    return timeout, baza_key, opendata_key, nhtsa_enabled


def _run_external_providers(providers: list[tuple]) -> tuple[dict | None, list[str]]:
    errors = []
    for fn, args in providers:
        try:
            result = fn(*args)
            if result is not None:
                return result, errors
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, RuntimeError) as exc:
            errors.append(str(exc))
    return None, errors


def _build_miss_result(
    matched_by: str,
    external_configured: bool,
    external_errors: list[str],
    license_plate: str = "",
    vin: str = "",
) -> dict:
    if not external_configured:
        source_label = "Не знайдено в базі СТО (зовнішній API не підключено)"
    elif external_errors:
        source_label = "Не знайдено в базі СТО (зовнішній API тимчасово недоступний)"
    else:
        source_label = "Авто не знайдено в базі СТО та онлайн-базах"

    return {
        "found": False,
        "matched_by": matched_by,
        "source": "not_found",
        "source_label": source_label,
        "external_configured": external_configured,
        "external_error": "; ".join(external_errors) if external_errors else "",
        "license_plate": license_plate,
        "vin": vin,
        "car": None,
        "client": None,
    }


def lookup_car_by_plate(raw_plate: str | None) -> dict:
    """Шукає дані автомобіля та власника за держномером: спершу в базі СТО, далі через зовнішній API."""
    if is_no_plate_value(raw_plate):
        from django.core.exceptions import ValidationError

        raise ValidationError("Для авто без номера («БН») введіть VIN-код для пошуку.")
    plate = validate_license_plate(raw_plate)

    local_car = (
        Car.objects.select_related("owner", "car_class")
        .filter(license_plate=plate)
        .first()
    )
    if local_car is not None:
        return _build_local_result(local_car, matched_by="plate")

    timeout, baza_key, opendata_key, _ = _get_lookup_config()
    providers = []
    if baza_key:
        providers.append((_lookup_baza_gai, ("nomer", plate, baza_key, timeout, "plate", plate, "")))
    if opendata_key:
        providers.append((_lookup_opendatabot, ("number", plate, opendata_key, timeout, "plate", plate, "")))

    result, external_errors = _run_external_providers(providers)
    if result is not None:
        return result

    return _build_miss_result(
        matched_by="plate",
        external_configured=bool(providers),
        external_errors=external_errors,
        license_plate=plate,
    )


def lookup_car_by_vin(raw_vin: str | None) -> dict:
    """Шукає дані автомобіля та власника за VIN-кодом: спершу в базі СТО, далі через інтернет-бази."""
    vin = validate_vin(raw_vin)

    local_car = (
        Car.objects.select_related("owner", "car_class")
        .filter(vin=vin)
        .first()
    )
    if local_car is not None:
        return _build_local_result(local_car, matched_by="vin")

    timeout, baza_key, opendata_key, nhtsa_enabled = _get_lookup_config()
    providers = []
    if baza_key:
        providers.append((_lookup_baza_gai, ("vin", vin, baza_key, timeout, "vin", "", vin)))
    if opendata_key:
        providers.append((_lookup_opendatabot, ("vin", vin, opendata_key, timeout, "vin", "", vin)))
    if nhtsa_enabled:
        providers.append((_lookup_nhtsa_vin, (vin, timeout)))

    result, external_errors = _run_external_providers(providers)
    if result is not None:
        return result

    wmi_result = _lookup_wmi_fallback(vin)
    if wmi_result is not None:
        return wmi_result

    return _build_miss_result(
        matched_by="vin",
        external_configured=bool(providers),
        external_errors=external_errors,
        vin=vin,
    )


def lookup_car(vin: str | None = None, plate: str | None = None) -> dict:
    """Пріоритет пошуку: якщо передано VIN — шукає за VIN, інакше — за держномером."""
    if (vin or "").strip():
        return lookup_car_by_vin(vin)
    return lookup_car_by_plate(plate)
