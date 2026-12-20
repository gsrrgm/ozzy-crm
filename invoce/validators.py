import re

from django.core.exceptions import ValidationError

# Таблиця відповідності кириличних літер їхнім латинським візуальним двійникам
# (використовуються у стандартних українських держномерах)
UKR_PLATE_MAP = str.maketrans(
    "АВЕІКМНОРСТХУ",
    "ABEIKMHOPCTXY",
)

STANDARD_UA_PLATE_RE = re.compile(r"^[A-Z]{2}\d{4}[A-Z]{2}$")
STANDARD_VIN_RE = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")
CYRILLIC_RE = re.compile(r"[А-ЯЁІЇЄҐ]")


def normalize_license_plate(value: str | None) -> str:
    """Нормалізує держномер: прибирає пробіли/дефіси, переводить у верхній регістр та кириличні двійники в латиницю."""
    cleaned = re.sub(r"[\s\-]+", "", (value or "").strip()).upper()
    return cleaned.translate(UKR_PLATE_MAP)


def normalize_vin(value: str | None) -> str:
    """Нормалізує VIN-код: прибирає пробіли/дефіси та переводить у верхній регістр."""
    return re.sub(r"[\s\-]+", "", (value or "").strip()).upper()


def validate_vin(value: str | None) -> str:
    """Перевіряє стандартний 17-символьний VIN-код (без кирилиці та символів I, O, Q)."""
    vin = normalize_vin(value)

    if not vin:
        raise ValidationError("Введіть VIN-код авто.")

    if CYRILLIC_RE.search(vin):
        raise ValidationError(
            "VIN-код може містити тільки латинські літери та цифри. Перемкніть розкладку."
        )

    if len(vin) != 17:
        raise ValidationError(
            f"VIN-код має містити рівно 17 символів (зараз: {len(vin)})."
        )

    forbidden = sorted({c for c in vin if c in "IOQ"})
    if forbidden:
        raise ValidationError(
            f"Символи {', '.join(forbidden)} заборонені у VIN-кодах (щоб не плутати з 1 та 0)."
        )

    if not STANDARD_VIN_RE.match(vin):
        raise ValidationError(
            "Невірний формат VIN-коду. Дозволені лише латинські літери та цифри."
        )

    return vin


def validate_license_plate(value: str | None) -> str:
    """Перевіряє, що держномер відповідає стандартному українському формату (AA 1111 BB)."""
    plate = normalize_license_plate(value)

    if not plate:
        raise ValidationError("Введіть держномер авто.")

    forbidden_cyrillic = CYRILLIC_RE.findall(plate)
    if forbidden_cyrillic:
        forbidden = ", ".join(sorted(set(forbidden_cyrillic)))
        raise ValidationError(
            f"Номер містить недопустимі кириличні літери: {forbidden}. "
            "Використовуйте стандартні символи українських номерів."
        )

    if not STANDARD_UA_PLATE_RE.match(plate):
        raise ValidationError(
            "Невірний формат держномера. Має бути: 2 літери, 4 цифри, 2 літери (напр. AA 1111 BB)."
        )

    return plate
