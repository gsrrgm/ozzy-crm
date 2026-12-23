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
NO_PLATE_LABEL = "БН"
_LATIN_OR_MIXED_BN = {"BN", "BH", "БH", "BН"}


def is_no_plate_value(value: str | None) -> bool:
    """Перевіряє, чи вказано строго українське «БН» (безномерний)."""
    cleaned = re.sub(r"[\s\-]+", "", (value or "").strip()).upper()
    return cleaned == NO_PLATE_LABEL


def normalize_license_plate(value: str | None) -> str:
    """Нормалізує держномер: для «БН» повертає «БН», інакше прибирає пробіли/дефіси та транслітерує двійники."""
    cleaned = re.sub(r"[\s\-]+", "", (value or "").strip()).upper()
    if cleaned == NO_PLATE_LABEL:
        return NO_PLATE_LABEL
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


def validate_license_plate(value: str | None, *, allow_no_plate: bool = False) -> str | None:
    """Перевіряє держномер (AA 1111 BB) або, за allow_no_plate=True, українське «БН» чи порожнє значення."""
    raw_compact = re.sub(r"[\s\-]+", "", (value or "").strip()).upper()

    if not raw_compact:
        if allow_no_plate:
            return None
        raise ValidationError("Введіть держномер авто.")

    if raw_compact == NO_PLATE_LABEL:
        if allow_no_plate:
            return None
        raise ValidationError(
            "Для безномерного авто («БН») обов'язково вкажіть 17-символьний VIN-код."
        )

    if raw_compact in _LATIN_OR_MIXED_BN:
        raise ValidationError(
            "Безномерне авто вказується лише українською «БН» (разом із VIN-кодом)."
        )

    plate = normalize_license_plate(value)

    forbidden_cyrillic = CYRILLIC_RE.findall(plate)
    if forbidden_cyrillic:
        forbidden = ", ".join(sorted(set(forbidden_cyrillic)))
        raise ValidationError(
            f"Номер містить недопустимі кириличні літери: {forbidden}. "
            "Використовуйте формат AA 1111 BB або українське «БН» (за наявності VIN)."
        )

    if not STANDARD_UA_PLATE_RE.match(plate):
        raise ValidationError(
            "Невірний формат держномера. Має бути AA 1111 BB або «БН» (за наявності VIN)."
        )

    return plate
