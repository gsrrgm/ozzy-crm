from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from invoce.lookup import lookup_car


class Command(BaseCommand):
    help = "Перевіряє підключення бази СТО та зовнішніх API (Baza-GAI / Opendatabot / NHTSA) за держномером або VIN."

    def add_arguments(self, parser):
        parser.add_argument("query", type=str, help="Держномер (AA1111BB) або 17-символьний VIN")

    def handle(self, *args, **options):
        baza_configured = bool(getattr(settings, "BAZA_GAI_API_KEY", "").strip())
        odb_configured = bool(getattr(settings, "OPENDATABOT_API_KEY", "").strip())

        self.stdout.write(
            f"Baza-GAI API: {'налаштовано' if baza_configured else 'ключ не задано'}"
        )
        self.stdout.write(
            f"Opendatabot API: {'налаштовано' if odb_configured else 'ключ не задано'}"
        )

        raw = (options["query"] or "").strip()
        compact = raw.replace(" ", "").replace("-", "")
        try:
            if len(compact) == 17:
                result = lookup_car(vin=raw)
            else:
                result = lookup_car(plate=raw)
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages)) from exc

        if result.get("matched_by") == "vin":
            self.stdout.write(f"Нормалізований VIN: {result['vin']}")
        else:
            self.stdout.write(f"Нормалізований номер: {result['license_plate']}")
        self.stdout.write(f"Джерело: {result['source_label']} ({result['source']})")

        if result["found"] and result["car"]:
            car = result["car"]
            self.stdout.write(
                self.style.SUCCESS(
                    f"Знайдено: {car['brand']} {car['model']} "
                    f"(рік: {car.get('year') or '-'}, колір: {car.get('color') or '-'}, VIN: {car.get('vin') or '-'})"
                )
            )
            if result["client"]:
                client = result["client"]
                self.stdout.write(
                    f"Клієнт: {client['first_name']} {client['last_name']} ({client['phone']})"
                )
        else:
            if result.get("external_error"):
                self.stdout.write(self.style.WARNING(f"Помилка API: {result['external_error']}"))
            self.stdout.write(self.style.WARNING("Авто не знайдено."))
