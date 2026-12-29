import json
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from storage.models import Brand, Category, Material


class Command(BaseCommand):
    help = "Ідемпотентно завантажує початкові категорії, бренди та матеріали складу з data/*.json."

    def handle(self, *args, **options):
        data_dir = Path(settings.BASE_DIR) / "data"

        brand_by_pk = {}
        brand_file = data_dir / "brand.json"
        if brand_file.exists():
            for row in json.loads(brand_file.read_text(encoding="utf-8")):
                fields = row.get("fields", {})
                brand, _ = Brand.objects.get_or_create(
                    name=fields["name"],
                    defaults={"country": fields.get("country", "")},
                )
                brand_by_pk[row["pk"]] = brand

        cat_by_pk = {}
        cat_file = data_dir / "category.json"
        if cat_file.exists():
            raw_cats = json.loads(cat_file.read_text(encoding="utf-8"))
            for row in raw_cats:
                fields = row.get("fields", {})
                slug = fields.get("slug") or ""
                lookup = {"slug": slug} if slug else {"name": fields["name"]}
                cat, _ = Category.objects.get_or_create(
                    **lookup,
                    defaults={"name": fields["name"]},
                )
                cat_by_pk[row["pk"]] = cat
            for row in raw_cats:
                parent_pk = row.get("fields", {}).get("parent")
                if parent_pk and parent_pk in cat_by_pk and row["pk"] in cat_by_pk:
                    cat = cat_by_pk[row["pk"]]
                    if cat.parent_id != cat_by_pk[parent_pk].pk:
                        cat.parent = cat_by_pk[parent_pk]
                        cat.save(update_fields=["parent"])

        created_cnt = 0
        existing_cnt = 0
        for fname in ("dyna.json", "3m_abrasiv.json"):
            fpath = data_dir / fname
            if not fpath.exists():
                continue
            for row in json.loads(fpath.read_text(encoding="utf-8")):
                fields = row.get("fields", {})
                brand = brand_by_pk.get(fields.get("brand"))
                category = cat_by_pk.get(fields.get("category"))
                if not brand or not category:
                    continue
                _, created = Material.objects.get_or_create(
                    article=fields["article"],
                    defaults={
                        "name": fields["name"],
                        "brand": brand,
                        "category": category,
                        "quantity": Decimal(str(fields.get("quantity", "0"))),
                        "price_per_unit": Decimal(str(fields.get("price_per_unit", "0"))),
                        "unit": fields.get("unit", "pcs"),
                        "min_limit": Decimal(str(fields.get("min_limit", "0"))),
                    },
                )
                if created:
                    created_cnt += 1
                else:
                    existing_cnt += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Склад оновлено: бренди={len(brand_by_pk)}, категорії={len(cat_by_pk)}, "
                f"додано матеріалів={created_cnt}, вже існували={existing_cnt}."
            )
        )
