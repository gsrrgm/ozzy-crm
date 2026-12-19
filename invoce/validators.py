import re

from django.core.exceptions import ValidationError

# Таблиця відповідності кириличних літер їхнім латинським візуальним двійникам
# (використовуються у стандартних українських держномерах)
UKR_PLATE_MAP = str.maketrans(
    "АВЕІКМНОРСТХУ",
    "ABEIKMHOPCTXY",
)

STANDARD_UA_PLATE_RE = re.compile(r"^[A-Z]{2}\d{4}[A-Z]{2}$")
CYRILLIC_RE = re.compile(r"[А-ЯЁІЇЄҐ]")


def normalize_license_plate(value: str | None) -> str:
    """Нормалізує держномер: прибирає пробіли/дефіси, переводить у верхній регістр та кириличні двійники в латиницю."""
    cleaned = re.sub(r"[\s\-]+", "", (value or "").strip()).upper()
    return cleaned.translate(UKR_PLATE_MAP)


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
