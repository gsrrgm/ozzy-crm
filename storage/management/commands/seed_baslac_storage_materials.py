from decimal import Decimal, ROUND_HALF_UP

from django.core.management.base import BaseCommand
from django.db import transaction

from storage.models import Brand, Category, Material


EUR_TO_UAH_RATE = Decimal("48")
DISCOUNT_PERCENT = Decimal("15")

# Мапінг секцій прейскуранта «Прейскурант цін на лакофарбові матеріали» (стор. 2–3 PDF)
CATEGORY_SPECS = {
    "laky": {"name": "Лаки", "slug": "laky"},
    "shpatlivka": {"name": "Шпатлівка", "slug": "shpatlivka"},
    "grunty": {"name": "Грунти", "slug": "grunty"},
    "zatverdjavachi": {"name": "Затверджувачі", "slug": "zatverdjavachi"},
    "ochyshchuvachi": {"name": "Очищувачі", "slug": "ochyshchuvachi"},
    "rozchinnyky": {"name": "Розчинники", "slug": "rozchinnyky"},
    "dodatky": {"name": "Додатки", "slug": "dodatky"},
}

# Усі 59 позицій із розділу «Прейскурант цін на лакофарбові матеріали» (стор. 2–3 PDF):
# - article: унікальний SKU з урахуванням тари (різні фасовки мають різну ціну за 1 л)
# - dealer_eur: колонка «Ціна для дилерів: євро/л» (або євро/шт для 40-620, 27-10, 57-10, 56-20, лінійки)
# - divisor: об'єм тари у л для позицій, де дилерська ціна в PDF вказана за банку "шт" (0.75, 0.9, 0.45), щоб отримати ціну за 1 л
# - unit: "l" для всіх рідких матеріалів, "kg" для шпатлівки 12-20, "pcs" для нелітрових витратників (56-20, лінійка)
BASLAC_PRICE_LIST = [
    # --- Лаки ---
    {"article": "BAS-40-10-1L", "name": 'baslac 40-10 2K Лак для панелей, "швидкий" (2:1+10%) 1л', "category_key": "laky", "dealer_eur": "21.48", "divisor": "1", "unit": "l"},
    {"article": "BAS-40-10-5L", "name": 'baslac 40-10 2K Лак для панелей, "швидкий" (2:1+10%) 5л', "category_key": "laky", "dealer_eur": "20.02", "divisor": "1", "unit": "l"},
    {"article": "BAS-40-40-1L", "name": "baslac 40-40 2K Лак універсальний HS / MS (2:1+10%) 1л", "category_key": "laky", "dealer_eur": "21.48", "divisor": "1", "unit": "l"},
    {"article": "BAS-40-40-5L", "name": "baslac 40-40 2K Лак універсальний HS / MS (2:1+10%) 5л", "category_key": "laky", "dealer_eur": "20.02", "divisor": "1", "unit": "l"},
    {"article": "BAS-40-100-5L", "name": "baslac 40-100 2K Лак прозорий швидкий 5л", "category_key": "laky", "dealer_eur": "28.39", "divisor": "1", "unit": "l"},
    {"article": "BAS-40-440-1L", "name": "baslac 40-440 2K Лак VOC (2:1) 1л", "category_key": "laky", "dealer_eur": "24.19", "divisor": "1", "unit": "l"},
    {"article": "BAS-40-440-5L", "name": "baslac 40-440 2K Лак VOC (2:1) 5л", "category_key": "laky", "dealer_eur": "23.47", "divisor": "1", "unit": "l"},
    {"article": "BAS-40-450-1L", "name": "baslac 40-450 2K Лак універсальний VOC (2:1) 1л", "category_key": "laky", "dealer_eur": "25.39", "divisor": "1", "unit": "l"},
    {"article": "BAS-40-450-5L", "name": "baslac 40-450 2K Лак універсальний VOC (2:1) 5л", "category_key": "laky", "dealer_eur": "24.65", "divisor": "1", "unit": "l"},
    {"article": "BAS-40-510-2L", "name": "baslac 40-510 2K Лак прозорий повітряної сушки VOC (4:1) 2л", "category_key": "laky", "dealer_eur": "25.59", "divisor": "1", "unit": "l"},
    {"article": "BAS-40-620-0.75L", "name": "baslac 40-620 2K Лак прозорий матовий 0,75л", "category_key": "laky", "dealer_eur": "31.16", "divisor": "0.75", "unit": "l"},
    # --- Шпатлівки ---
    {"article": "BAS-12-20-1.5KG", "name": "baslac 12-20 Шпатлівка універсальна 1,5кг", "category_key": "shpatlivka", "dealer_eur": "12.90", "divisor": "1", "unit": "kg"},
    {"article": "BAS-56-20-1PCS", "name": "baslac 56-20 Затверджувач для шпатлівки (0,04 кг/шт)", "category_key": "shpatlivka", "dealer_eur": "3.04", "divisor": "1", "unit": "pcs"},
    # --- Грунти-наповнювачі ---
    {"article": "BAS-20-24-1L", "name": "baslac 20-24 2K Грунт-наповнювач, сірий (4:1:1) 1л", "category_key": "grunty", "dealer_eur": "25.73", "divisor": "1", "unit": "l"},
    {"article": "BAS-20-24-4L", "name": "baslac 20-24 2K Грунт-наповнювач, сірий (4:1:1) 4л", "category_key": "grunty", "dealer_eur": "24.95", "divisor": "1", "unit": "l"},
    {"article": "BAS-20-34-1L", "name": "baslac 20-34 2K Грунт-наповнювач, білий (4:1:1) 1л", "category_key": "grunty", "dealer_eur": "26.21", "divisor": "1", "unit": "l"},
    {"article": "BAS-20-34-4L", "name": "baslac 20-34 2K Грунт-наповнювач, білий (4:1:1) 4л", "category_key": "grunty", "dealer_eur": "26.38", "divisor": "1", "unit": "l"},
    {"article": "BAS-20-94-1L", "name": "baslac 20-94 2K Грунт-наповнювач, чорний (4:1:1) 1л", "category_key": "grunty", "dealer_eur": "26.21", "divisor": "1", "unit": "l"},
    {"article": "BAS-20-94-4L", "name": "baslac 20-94 2K Грунт-наповнювач, чорний (4:1:1) 4л", "category_key": "grunty", "dealer_eur": "25.84", "divisor": "1", "unit": "l"},
    {"article": "BAS-20-35-3L", "name": "baslac 20-35 2K Грунт-наповнювач, білий, мокрий-по-мокрому 3л", "category_key": "grunty", "dealer_eur": "25.76", "divisor": "1", "unit": "l"},
    {"article": "BAS-20-95-3L", "name": "baslac 20-95 2K Грунт-наповнювач, чорний, мокрий-по-мокрому 3л", "category_key": "grunty", "dealer_eur": "25.76", "divisor": "1", "unit": "l"},
    {"article": "BAS-25-30-4L", "name": "baslac 25-30 2K Епоксидний грунт-наповнювач (4:1(55-10):2) 4л", "category_key": "grunty", "dealer_eur": "26.01", "divisor": "1", "unit": "l"},
    # --- Грунти ---
    {"article": "BAS-21-10-1L", "name": "baslac 21-10 1K Грунт для пластмас 1л", "category_key": "grunty", "dealer_eur": "30.98", "divisor": "1", "unit": "l"},
    {"article": "BAS-27-10-0.9L", "name": "baslac 27-10 2K Грунт фосфатуючий (2:1 (57-10) + 30%) 0,9л", "category_key": "grunty", "dealer_eur": "25.74", "divisor": "0.9", "unit": "l"},
    # --- Затверджувачі ---
    {"article": "BAS-50-15-0.5L", "name": 'baslac 50-15 Затверджувач "швидкий" 0,5л', "category_key": "zatverdjavachi", "dealer_eur": "27.38", "divisor": "1", "unit": "l"},
    {"article": "BAS-50-15-1L", "name": 'baslac 50-15 Затверджувач "швидкий" 1л', "category_key": "zatverdjavachi", "dealer_eur": "22.96", "divisor": "1", "unit": "l"},
    {"article": "BAS-50-15-2.5L", "name": 'baslac 50-15 Затверджувач "швидкий" 2,5л', "category_key": "zatverdjavachi", "dealer_eur": "21.82", "divisor": "1", "unit": "l"},
    {"article": "BAS-50-20-0.5L", "name": 'baslac 50-20 Затверджувач "нормальний" 0,5л', "category_key": "zatverdjavachi", "dealer_eur": "27.38", "divisor": "1", "unit": "l"},
    {"article": "BAS-50-20-1L", "name": 'baslac 50-20 Затверджувач "нормальний" 1л', "category_key": "zatverdjavachi", "dealer_eur": "22.96", "divisor": "1", "unit": "l"},
    {"article": "BAS-50-20-2.5L", "name": 'baslac 50-20 Затверджувач "нормальний" 2,5л', "category_key": "zatverdjavachi", "dealer_eur": "21.82", "divisor": "1", "unit": "l"},
    {"article": "BAS-50-30-0.5L", "name": 'baslac 50-30 Затверджувач "повільний" 0,5л', "category_key": "zatverdjavachi", "dealer_eur": "27.02", "divisor": "1", "unit": "l"},
    {"article": "BAS-50-30-1L", "name": 'baslac 50-30 Затверджувач "повільний" 1л', "category_key": "zatverdjavachi", "dealer_eur": "22.90", "divisor": "1", "unit": "l"},
    {"article": "BAS-50-30-2.5L", "name": 'baslac 50-30 Затверджувач "повільний" 2,5л', "category_key": "zatverdjavachi", "dealer_eur": "21.44", "divisor": "1", "unit": "l"},
    {"article": "BAS-50-415-0.5L", "name": 'baslac 50-415 Затверджувач "швидкий" для лаку VOC 0,5л', "category_key": "zatverdjavachi", "dealer_eur": "31.88", "divisor": "1", "unit": "l"},
    {"article": "BAS-50-415-2.5L", "name": 'baslac 50-415 Затверджувач "швидкий" для лаку VOC 2,5л', "category_key": "zatverdjavachi", "dealer_eur": "25.51", "divisor": "1", "unit": "l"},
    {"article": "BAS-50-420-0.5L", "name": 'baslac 50-420 Затверджувач "нормальний" для лаку VOC 0,5л', "category_key": "zatverdjavachi", "dealer_eur": "33.82", "divisor": "1", "unit": "l"},
    {"article": "BAS-50-420-2.5L", "name": 'baslac 50-420 Затверджувач "нормальний" для лаку VOC 2,5л', "category_key": "zatverdjavachi", "dealer_eur": "26.72", "divisor": "1", "unit": "l"},
    {"article": "BAS-50-430-0.5L", "name": 'baslac 50-430 Затверджувач "повільний" для лаку VOC 0,5л', "category_key": "zatverdjavachi", "dealer_eur": "32.66", "divisor": "1", "unit": "l"},
    {"article": "BAS-50-430-2.5L", "name": 'baslac 50-430 Затверджувач "повільний" для лаку VOC 2,5л', "category_key": "zatverdjavachi", "dealer_eur": "31.38", "divisor": "1", "unit": "l"},
    {"article": "BAS-50-510-0.5L", "name": "baslac 50-510 Затверджувач для лаку повітряної сушки 40-510 0,5л", "category_key": "zatverdjavachi", "dealer_eur": "51.06", "divisor": "1", "unit": "l"},
    {"article": "BAS-50-530-0.5L", "name": 'baslac 50-530 Затверджувач "повільний" для лаку 40-510 0,5л', "category_key": "zatverdjavachi", "dealer_eur": "69.70", "divisor": "1", "unit": "l"},
    {"article": "BAS-55-10-1L", "name": "baslac 55-10 Затверджувач епоксид. для грунту-нап. 25-30 1л", "category_key": "zatverdjavachi", "dealer_eur": "31.22", "divisor": "1", "unit": "l"},
    {"article": "BAS-57-10-0.45L", "name": "baslac 57-10 Затверджувач фосфатуючого грунту 0,45л", "category_key": "zatverdjavachi", "dealer_eur": "11.41", "divisor": "0.45", "unit": "l"},
    # --- Очищувачі ---
    {"article": "BAS-70-10-5L", "name": "baslac 70-10 Антисіліконовий очищувач 5л", "category_key": "ochyshchuvachi", "dealer_eur": "7.26", "divisor": "1", "unit": "l"},
    {"article": "BAS-70-10-1L", "name": "baslac 70-10 Антисіліконовий очищувач 1л", "category_key": "ochyshchuvachi", "dealer_eur": "7.63", "divisor": "1", "unit": "l"},
    {"article": "BAS-70-20-1L", "name": "baslac 70-20 Очищувач для пластмас 1л", "category_key": "ochyshchuvachi", "dealer_eur": "14.79", "divisor": "1", "unit": "l"},
    {"article": "BAS-70-45-5L", "name": "baslac 70-45 Очищувач 5л", "category_key": "ochyshchuvachi", "dealer_eur": "10.49", "divisor": "1", "unit": "l"},
    # --- Розчинники ---
    {"article": "BAS-60-10-5L", "name": 'baslac 60-10 Розчинник універсальний "швидкий" 5л', "category_key": "rozchinnyky", "dealer_eur": "10.30", "divisor": "1", "unit": "l"},
    {"article": "BAS-60-20-1L", "name": 'baslac 60-20 Розчинник універсальний "нормальний" 1л', "category_key": "rozchinnyky", "dealer_eur": "11.02", "divisor": "1", "unit": "l"},
    {"article": "BAS-60-20-5L", "name": 'baslac 60-20 Розчинник універсальний "нормальний" 5л', "category_key": "rozchinnyky", "dealer_eur": "9.87", "divisor": "1", "unit": "l"},
    {"article": "BAS-60-30-5L", "name": 'baslac 60-30 Розчинник універсальний "повільний" 5л', "category_key": "rozchinnyky", "dealer_eur": "9.87", "divisor": "1", "unit": "l"},
    {"article": "BAS-60-40-1L", "name": 'baslac 60-40 Розчинник універсальний "екстра повільний" 1л', "category_key": "rozchinnyky", "dealer_eur": "11.02", "divisor": "1", "unit": "l"},
    {"article": "BAS-65-10-0.5L", "name": "baslac 65-10 Розчинник для фарбування методом переходу 0,5л", "category_key": "rozchinnyky", "dealer_eur": "16.58", "divisor": "1", "unit": "l"},
    # --- Добавки ---
    {"article": "BAS-60-05-1L", "name": "baslac 60-05 Добавка прискорююча 1л", "category_key": "dodatky", "dealer_eur": "11.90", "divisor": "1", "unit": "l"},
    {"article": "BAS-80-10-1L", "name": "baslac 80-10 Добавка - пластифікатор 1л", "category_key": "dodatky", "dealer_eur": "38.59", "divisor": "1", "unit": "l"},
    {"article": "BAS-80-20-1L", "name": "baslac 80-20 Добавка матуюча 1л", "category_key": "dodatky", "dealer_eur": "38.11", "divisor": "1", "unit": "l"},
    {"article": "BAS-80-30-1L", "name": "baslac 80-30 Добавка для пластмас 1л", "category_key": "dodatky", "dealer_eur": "34.87", "divisor": "1", "unit": "l"},
    {"article": "BAS-30-S00-3.5L", "name": "baslac 30-S00 Конвертер акриловий (лак для змішування) 3,5л", "category_key": "dodatky", "dealer_eur": "22.48", "divisor": "1", "unit": "l"},
    # --- Лінійки для приготування фарб ---
    {"article": "BAS-STICK-350MM", "name": "BASLAC STICK 2:1:10%:30% + 4:1:1:2 350MM", "category_key": "dodatky", "dealer_eur": "4.79", "divisor": "1", "unit": "pcs"},
]


def compute_uah_unit_price(
    dealer_eur: str | Decimal,
    divisor: str | Decimal = "1",
    rate: Decimal = EUR_TO_UAH_RATE,
    discount_pct: Decimal = DISCOUNT_PERCENT,
) -> Decimal:
    """Дилерська ціна в євро (/ об'єм тари, якщо вказано за банку) × курс EUR − знижка % (у грн за 1 л / кг / шт)."""
    discount_factor = (Decimal("100") - Decimal(discount_pct)) / Decimal("100")
    raw = (Decimal(str(dealer_eur)) / Decimal(str(divisor))) * Decimal(rate) * discount_factor
    return raw.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class Command(BaseCommand):
    help = (
        "Імпортує розділ «Прейскурант цін на лакофарбові матеріали» baslac (59 позицій, ціна за 1 л) "
        "із перерахунком дилерської ціни євро → грн за курсом 48 та знижкою 15%."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--rate",
            type=str,
            default=str(EUR_TO_UAH_RATE),
            help="Курс євро до гривні (за замовчуванням 48).",
        )
        parser.add_argument(
            "--discount",
            type=str,
            default=str(DISCOUNT_PERCENT),
            help="Знижка у відсотках від дилерської ціни (за замовчуванням 15).",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        rate = Decimal(str(options["rate"]))
        discount_pct = Decimal(str(options["discount"]))

        brand = Brand.objects.filter(name__iexact="baslac").first()
        if brand is None:
            brand = Brand.objects.create(name="baslac", country="DE")

        categories = {}
        for key, spec in CATEGORY_SPECS.items():
            cat = (
                Category.objects.filter(slug=spec["slug"]).first()
                or Category.objects.filter(name__iexact=spec["name"]).first()
            )
            if cat is None:
                cat = Category.objects.create(name=spec["name"], slug=spec["slug"])
            categories[key] = cat

        created_cnt = 0
        updated_cnt = 0
        for row in BASLAC_PRICE_LIST:
            price_uah = compute_uah_unit_price(
                row["dealer_eur"],
                row["divisor"],
                rate=rate,
                discount_pct=discount_pct,
            )
            existing = Material.objects.filter(article=row["article"]).first()
            if existing is None:
                Material.objects.create(
                    article=row["article"],
                    name=row["name"],
                    category=categories[row["category_key"]],
                    brand=brand,
                    quantity=Decimal("0.000"),
                    min_limit=Decimal("1.000"),
                    price_per_unit=price_uah,
                    unit=row["unit"],
                )
                created_cnt += 1
            else:
                existing.name = row["name"]
                existing.category = categories[row["category_key"]]
                existing.brand = brand
                existing.price_per_unit = price_uah
                existing.unit = row["unit"]
                existing.save(update_fields=["name", "category", "brand", "price_per_unit", "unit"])
                updated_cnt += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"baslac (дилер, курс={rate}, знижка={discount_pct}%): "
                f"додано={created_cnt}, оновлено={updated_cnt}, всього={len(BASLAC_PRICE_LIST)}."
            )
        )
