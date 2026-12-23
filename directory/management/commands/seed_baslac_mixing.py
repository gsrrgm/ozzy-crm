from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from directory.models import MixingScheme, PaintProduct

# Початкові дані baslac (позиції з 0.000 інтерпретуються як не задані — density_g_cm3=None)
BASLAC_PRODUCTS = [
    # Бази / Емалі
    {"code": "BAS-45", "name": "baslac 45-Line Базова фарба (металік/перламутр)", "category": "base", "density": "0.945"},
    {"code": "BAS-35", "name": "baslac 35-Line Акрилова 2К емаль", "category": "base", "density": "1.030"},
    {"code": "BAS-38", "name": "baslac 38-Line 2К емаль (спецвідтінки)", "category": "base", "density": "0.000"},
    # Лаки
    {"code": "40-10", "name": "baslac 40-10 Прозорий лак HS 2:1", "category": "clearcoat", "density": "0.990"},
    {"code": "40-20", "name": "baslac 40-20 Швидкий прозорий лак Fast", "category": "clearcoat", "density": "0.985"},
    {"code": "40-40", "name": "baslac 40-40 Універсальний лак UHS", "category": "clearcoat", "density": "1.005"},
    {"code": "40-50", "name": "baslac 40-50 Прозорий лак MS", "category": "clearcoat", "density": "0.960"},
    # Ґрунти / Наповнювачі
    {"code": "20-25", "name": "baslac 20-25 Ґрунт-наповнювач HS 4:1", "category": "primer", "density": "1.480"},
    {"code": "20-45", "name": "baslac 20-45 Багатофункціональний ґрунт HS 5:1", "category": "primer", "density": "1.440"},
    {"code": "20-95", "name": "baslac 20-95 Ґрунт мокрий по мокрому (Non-Sanding)", "category": "primer", "density": "1.320"},
    {"code": "20-12", "name": "baslac 20-12 Кислотний протравлюючий ґрунт 1:1", "category": "primer", "density": "0.000"},
    # Затверджувачі
    {"code": "50-10", "name": "baslac 50-10 Затверджувач швидкий", "category": "hardener", "density": "1.045"},
    {"code": "50-15", "name": "baslac 50-15 Затверджувач стандартний", "category": "hardener", "density": "1.055"},
    {"code": "50-20", "name": "baslac 50-20 Затверджувач повільний", "category": "hardener", "density": "1.060"},
    {"code": "50-40", "name": "baslac 50-40 Затверджувач для ґрунту", "category": "hardener", "density": "1.040"},
    # Розчинники / Розріджувачі
    {"code": "60-10", "name": "baslac 60-10 Розріджувач швидкий", "category": "reducer", "density": "0.865"},
    {"code": "60-20", "name": "baslac 60-20 Розріджувач стандартний", "category": "reducer", "density": "0.870"},
    {"code": "60-30", "name": "baslac 60-30 Розріджувач повільний", "category": "reducer", "density": "0.880"},
    {"code": "60-40", "name": "baslac 60-40 Розріджувач для переходів", "category": "reducer", "density": "0.860"},
    # Добавки
    {"code": "70-10", "name": "baslac 70-10 Еластифікатор (для пластику)", "category": "additive", "density": "0.970"},
    {"code": "70-20", "name": "baslac 70-20 Прискорювач сушіння", "category": "additive", "density": "0.920"},
    {"code": "70-30", "name": "baslac 70-30 Матуюча добавка", "category": "additive", "density": "0.000"},
]

BASLAC_SCHEMES = [
    {
        "name": "baslac 40-10 Лак HS (2:1 + 10%)",
        "base_code": "40-10",
        "hardener_code": "50-15",
        "reducer_code": "60-20",
        "additive_code": None,
        "base_parts": "100",
        "hardener_parts": "50",
        "reducer_parts": "10",
        "additive_parts": "0",
        "notes": "Стандартна пропорція 2:1 + 10% розріджувача",
    },
    {
        "name": "baslac 40-40 Лак UHS (2:1 + 10%)",
        "base_code": "40-40",
        "hardener_code": "50-15",
        "reducer_code": "60-20",
        "additive_code": None,
        "base_parts": "100",
        "hardener_parts": "50",
        "reducer_parts": "10",
        "additive_parts": "0",
        "notes": "Пропорція 2:1 + 10% розріджувача",
    },
    {
        "name": "baslac 40-20 Швидкий лак (2:1 + 10%)",
        "base_code": "40-20",
        "hardener_code": "50-10",
        "reducer_code": "60-10",
        "additive_code": None,
        "base_parts": "100",
        "hardener_parts": "50",
        "reducer_parts": "10",
        "additive_parts": "0",
        "notes": "Швидкий ремонт 1–2 деталей",
    },
    {
        "name": "baslac 45-Line Базова фарба (2:1 з розчинником)",
        "base_code": "BAS-45",
        "hardener_code": None,
        "reducer_code": "60-20",
        "additive_code": None,
        "base_parts": "100",
        "hardener_parts": "0",
        "reducer_parts": "50",
        "additive_parts": "0",
        "notes": "1К база, розведення 100:50 (2:1)",
    },
    {
        "name": "baslac 35-Line Акрилова 2К емаль (2:1 + 10%)",
        "base_code": "BAS-35",
        "hardener_code": "50-15",
        "reducer_code": "60-20",
        "additive_code": None,
        "base_parts": "100",
        "hardener_parts": "50",
        "reducer_parts": "10",
        "additive_parts": "0",
        "notes": "2К акрил 2:1 + 10% розріджувача",
    },
    {
        "name": "baslac 20-25 Ґрунт-наповнювач HS (4:1 + 20%)",
        "base_code": "20-25",
        "hardener_code": "50-40",
        "reducer_code": "60-20",
        "additive_code": None,
        "base_parts": "100",
        "hardener_parts": "25",
        "reducer_parts": "20",
        "additive_parts": "0",
        "notes": "Наповнювач 4:1 + 20% розріджувача",
    },
    {
        "name": "baslac 20-45 Ґрунт HS 5:1 (+ 20%)",
        "base_code": "20-45",
        "hardener_code": "50-40",
        "reducer_code": "60-20",
        "additive_code": None,
        "base_parts": "100",
        "hardener_parts": "20",
        "reducer_parts": "20",
        "additive_parts": "0",
        "notes": "Пропорція 5:1 + 20% розріджувача",
    },
    {
        "name": "baslac 40-10 Лак для пластику (2:1 + 15% еластифікатора + 10%)",
        "base_code": "40-10",
        "hardener_code": "50-15",
        "reducer_code": "60-20",
        "additive_code": "70-10",
        "base_parts": "100",
        "hardener_parts": "50",
        "reducer_parts": "10",
        "additive_parts": "15",
        "notes": "З додаванням 15% еластифікатора 70-10",
    },
]


class Command(BaseCommand):
    help = "Заповнює довідник початковими ЛФМ-продуктами та схемами змішування baslac."

    def handle(self, *args, **options):
        created_products = 0
        updated_products = 0
        unset_density_count = 0
        created_schemes = 0
        updated_schemes = 0

        with transaction.atomic():
            products_by_code = {}
            for item in BASLAC_PRODUCTS:
                raw_density = Decimal(item["density"])
                if raw_density <= 0:
                    density_val = None
                    unset_density_count += 1
                else:
                    density_val = raw_density

                obj, created = PaintProduct.objects.update_or_create(
                    code=item["code"],
                    defaults={
                        "name": item["name"],
                        "category": item["category"],
                        "density_g_cm3": density_val,
                        "is_active": True,
                    },
                )
                products_by_code[obj.code] = obj
                if created:
                    created_products += 1
                else:
                    updated_products += 1

            for sch in BASLAC_SCHEMES:
                base_product = products_by_code[sch["base_code"]]
                hardener = products_by_code[sch["hardener_code"]] if sch["hardener_code"] else None
                reducer = products_by_code[sch["reducer_code"]] if sch["reducer_code"] else None
                additive = products_by_code[sch["additive_code"]] if sch["additive_code"] else None

                _, created = MixingScheme.objects.update_or_create(
                    name=sch["name"],
                    defaults={
                        "base_product": base_product,
                        "hardener": hardener,
                        "reducer": reducer,
                        "additive": additive,
                        "base_parts": Decimal(sch["base_parts"]),
                        "hardener_parts": Decimal(sch["hardener_parts"]),
                        "reducer_parts": Decimal(sch["reducer_parts"]),
                        "additive_parts": Decimal(sch["additive_parts"]),
                        "is_active": True,
                        "notes": sch["notes"],
                    },
                )
                if created:
                    created_schemes += 1
                else:
                    updated_schemes += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"baslac продукти: створено {created_products}, оновлено {updated_products} "
                f"(без заданої густини / 0.000: {unset_density_count}). "
                f"Схеми змішування: створено {created_schemes}, оновлено {updated_schemes}."
            )
        )
