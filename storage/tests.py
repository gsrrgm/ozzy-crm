from decimal import Decimal
from io import StringIO
import json

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from storage.models import Brand, Category, Material, StorageMixingRecipe, StorageMixingRecipeComponent
from storage.recipes import expand_material_recipe, write_off_storage_quantities


User = get_user_model()


class StorageWarehouseTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="storekeeper", password="pass12345")
        self.cat_paint = Category.objects.create(name="Фарби та лаки", slug="farby-ta-laky")
        self.cat_clear = Category.objects.create(
            name="Лаки HS", parent=self.cat_paint, slug="laky-hs"
        )
        self.cat_abrasives = Category.objects.create(name="Абразиви", slug="abrazyvy")

        self.brand_dyna = Brand.objects.create(name="Dynacoat", country="NL")
        self.brand_3m = Brand.objects.create(name="3M", country="USA")

        self.mat_clear = Material.objects.create(
            name="Лак Dynacoat 6000 HS",
            article="DYN-6000",
            category=self.cat_clear,
            brand=self.brand_dyna,
            quantity=Decimal("5.000"),
            min_limit=Decimal("2.000"),
            price_per_unit=Decimal("1200.00"),
            unit="pcs",
        )
        self.mat_low = Material.objects.create(
            name="Круг 3M Hookit P320",
            article="3M-320",
            category=self.cat_abrasives,
            brand=self.brand_3m,
            quantity=Decimal("2.000"),
            min_limit=Decimal("3.000"),
            price_per_unit=Decimal("25.00"),
            unit="pcs",
        )
        self.mat_out = Material.objects.create(
            name="Розчинник повільний",
            article="DYN-THIN",
            category=self.cat_paint,
            brand=self.brand_dyna,
            quantity=Decimal("0.000"),
            min_limit=Decimal("1.000"),
            price_per_unit=Decimal("450.00"),
            unit="l",
        )

    def test_requires_authentication(self):
        list_resp = self.client.get(reverse("storage:material_list"))
        self.assertEqual(list_resp.status_code, 302)

        for url in [
            reverse("storage:api_adjust_stock", args=[self.mat_clear.pk]),
            reverse("storage:api_create_material"),
            reverse("storage:api_create_category"),
            reverse("storage:api_create_brand"),
        ]:
            resp = self.client.post(url, data="{}", content_type="application/json")
            self.assertEqual(resp.status_code, 401)

    def test_material_list_filters_categories_hierarchy_brands_stock_and_search(self):
        self.client.force_login(self.user)
        url = reverse("storage:material_list")

        # Уся сторінка + мобільні класи + Select2
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Склад матеріалів")
        self.assertContains(resp, "ozzy-mat-card")
        self.assertContains(resp, "ozzy-cat-strip")
        self.assertContains(resp, "ozzy-select-dropdown")
        self.assertEqual(resp.context["summary"]["total_count"], 3)
        self.assertEqual(resp.context["summary"]["low_stock_count"], 1)
        self.assertEqual(resp.context["summary"]["out_of_stock_count"], 1)
        # 5*1200 + 2*25 + 0*450 = 6050.00
        self.assertEqual(resp.context["summary"]["total_value"], "6050.00")

        # Батьківська категорія включає і власні товари, і товари дочірніх підкатегорій
        parent_resp = self.client.get(url, {"category": self.cat_paint.pk})
        parent_ids = [m.pk for m in parent_resp.context["materials"]]
        self.assertEqual(set(parent_ids), {self.mat_clear.pk, self.mat_out.pk})

        # Дочірня категорія лише свої
        child_resp = self.client.get(url, {"category": self.cat_clear.pk})
        self.assertEqual([m.pk for m in child_resp.context["materials"]], [self.mat_clear.pk])

        # Фільтр за брендом і станом залишку
        low_resp = self.client.get(url, {"brand": self.brand_3m.pk, "stock": "low"})
        self.assertEqual([m.pk for m in low_resp.context["materials"]], [self.mat_low.pk])

        out_resp = self.client.get(url, {"stock": "out"})
        self.assertEqual([m.pk for m in out_resp.context["materials"]], [self.mat_out.pk])

        # Пошук за артикулом
        q_resp = self.client.get(url, {"q": "3M-320"})
        self.assertEqual([m.pk for m in q_resp.context["materials"]], [self.mat_low.pk])

        # Сортування за залишком за зростанням
        sort_resp = self.client.get(url, {"sort": "qty_asc"})
        self.assertEqual(
            [m.pk for m in sort_resp.context["materials"]],
            [self.mat_out.pk, self.mat_low.pk, self.mat_clear.pk],
        )

    def test_adjust_stock_and_crud_apis(self):
        self.client.force_login(self.user)

        # +1 до товару з нульовим залишком
        adj_url = reverse("storage:api_adjust_stock", args=[self.mat_out.pk])
        r1 = self.client.post(adj_url, data=json.dumps({"delta": 1}), content_type="application/json")
        self.assertEqual(r1.status_code, 200)
        d1 = r1.json()
        self.assertEqual(d1["material"]["formatted_quantity"], "1")
        self.assertEqual(d1["material"]["stock_status"], "low")
        self.assertEqual(d1["summary"]["out_of_stock_count"], 0)
        self.assertEqual(d1["summary"]["low_stock_count"], 2)

        # Списання нижче нуля обмежується 0
        r2 = self.client.post(adj_url, data=json.dumps({"delta": -5}), content_type="application/json")
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.json()["material"]["formatted_quantity"], "0")
        self.assertEqual(r2.json()["material"]["stock_status"], "out")

        # Швидке створення категорії (авто-slug) та бренду
        cat_resp = self.client.post(
            reverse("storage:api_create_category"),
            data=json.dumps({"name": "Шпатлівки та грунти", "parent": ""}),
            content_type="application/json",
        )
        self.assertEqual(cat_resp.status_code, 200)
        new_cat_id = cat_resp.json()["category"]["id"]
        self.assertTrue(Category.objects.get(pk=new_cat_id).slug)

        brand_resp = self.client.post(
            reverse("storage:api_create_brand"),
            data=json.dumps({"name": "Baslac", "country": "DE"}),
            content_type="application/json",
        )
        self.assertEqual(brand_resp.status_code, 200)
        new_brand_id = brand_resp.json()["brand"]["id"]

        # Створення нового матеріалу через API
        create_resp = self.client.post(
            reverse("storage:api_create_material"),
            data=json.dumps(
                {
                    "name": "Шпатлівка фінішна 1кг",
                    "article": "bas-fill-1",
                    "category": new_cat_id,
                    "brand": new_brand_id,
                    "unit": "kg",
                    "quantity": "3.5",
                    "min_limit": "1",
                    "price_per_unit": "380.00",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(create_resp.status_code, 200)
        created_mat = create_resp.json()["material"]
        self.assertEqual(created_mat["article"], "BAS-FILL-1")
        self.assertEqual(created_mat["stock_status"], "ok")

        # Редагування та видалення
        upd_resp = self.client.post(
            reverse("storage:api_update_material", args=[created_mat["id"]]),
            data=json.dumps(
                {
                    "name": "Шпатлівка фінішна 1кг (оновлена)",
                    "article": "BAS-FILL-1",
                    "category": new_cat_id,
                    "brand": new_brand_id,
                    "unit": "kg",
                    "quantity": "1.0",
                    "min_limit": "1",
                    "price_per_unit": "390.00",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(upd_resp.status_code, 200)
        self.assertEqual(upd_resp.json()["material"]["stock_status"], "low")

        del_resp = self.client.post(
            reverse("storage:api_delete_material", args=[created_mat["id"]]),
            content_type="application/json",
        )
        self.assertEqual(del_resp.status_code, 200)
        self.assertFalse(Material.objects.filter(pk=created_mat["id"]).exists())

    def test_seed_storage_materials_command_is_idempotent(self):
        out = StringIO()
        call_command("seed_storage_materials", stdout=out)
        self.assertIn("додано матеріалів=95", out.getvalue())

        mat = Material.objects.get(article="DYN-ART-500")
        mat.quantity = Decimal("4.000")
        mat.save(update_fields=["quantity"])

        out2 = StringIO()
        call_command("seed_storage_materials", stdout=out2)
        self.assertIn("додано матеріалів=0", out2.getvalue())
        mat.refresh_from_db()
        self.assertEqual(mat.quantity, Decimal("4.000"))


class StorageMixingRecipeTests(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name="ЛКМ", slug="lkm")
        self.brand = Brand.objects.create(name="baslac", country="DE")

        self.clear = Material.objects.create(
            name="Лак baslac 40-40",
            article="BAS-40-40",
            category=self.cat,
            brand=self.brand,
            quantity=Decimal("10.000"),
            price_per_unit=Decimal("1200.00"),
            unit="l",
        )
        self.hardener_fast = Material.objects.create(
            name="Затверджувач швидкий 50-15",
            article="BAS-50-15",
            category=self.cat,
            brand=self.brand,
            quantity=Decimal("5.000"),
            price_per_unit=Decimal("1600.00"),
            unit="l",
        )
        self.hardener_slow = Material.objects.create(
            name="Затверджувач повільний 50-20",
            article="BAS-50-20",
            category=self.cat,
            brand=self.brand,
            quantity=Decimal("4.000"),
            price_per_unit=Decimal("1700.00"),
            unit="l",
        )
        self.reducer = Material.objects.create(
            name="Розчинник 60-20",
            article="BAS-60-20",
            category=self.cat,
            brand=self.brand,
            quantity=Decimal("8.000"),
            price_per_unit=Decimal("500.00"),
            unit="l",
        )

    def test_multiple_recipes_default_uniqueness_and_proportional_expansion(self):
        # Рецепт 1: 100 : 50 : 10 (явно задана база з часткою 100)
        recipe_std = StorageMixingRecipe.objects.create(
            base_material=self.clear,
            name="Стандарт 2:1 + 10%",
            ratio_unit="volume",
            is_default=True,
        )
        StorageMixingRecipeComponent.objects.create(
            recipe=recipe_std, role="base", material=self.clear, ratio=Decimal("100.000"), sort_order=1
        )
        comp_hard = StorageMixingRecipeComponent.objects.create(
            recipe=recipe_std, role="hardener", material=self.hardener_fast, ratio=Decimal("50.000"), sort_order=2
        )
        StorageMixingRecipeComponent.objects.create(
            recipe=recipe_std, role="reducer", material=self.reducer, ratio=Decimal("10.000"), sort_order=3
        )

        # Рецепт 2: прямі коефіцієнти (без рядка base) і новий is_default=True скидає попередній default
        recipe_alt = StorageMixingRecipe.objects.create(
            base_material=self.clear,
            name="Повільний 2:1 + 20%",
            ratio_unit="weight",
            is_default=True,
        )
        StorageMixingRecipeComponent.objects.create(
            recipe=recipe_alt, role="hardener", material=self.hardener_slow, ratio=Decimal("0.500"), sort_order=1
        )
        StorageMixingRecipeComponent.objects.create(
            recipe=recipe_alt, role="reducer", material=self.reducer, ratio=Decimal("0.200"), sort_order=2
        )

        recipe_std.refresh_from_db()
        recipe_alt.refresh_from_db()
        self.assertFalse(recipe_std.is_default)
        self.assertTrue(recipe_alt.is_default)

        # Розгортання для 0.600 л лаку за recipe_std:
        # 0.6 * (50/100) = 0.300 л затверджувача (480.00 грн), 0.6 * (10/100) = 0.060 л розчинника (30.00 грн)
        # + база 0.6 * 1200 = 720.00 грн -> комплект 1230.00 грн
        exp_std = expand_material_recipe(self.clear, Decimal("0.600"), recipe=recipe_std)
        self.assertEqual(exp_std["recipe_id"], recipe_std.pk)
        self.assertEqual(len(exp_std["rows"]), 3)
        self.assertEqual(exp_std["rows"][0]["quantity"], "0.600")
        self.assertEqual(exp_std["rows"][1]["material_id"], self.hardener_fast.pk)
        self.assertEqual(exp_std["rows"][1]["quantity"], "0.300")
        self.assertEqual(exp_std["rows"][1]["line_total"], "480.00")
        self.assertEqual(exp_std["rows"][2]["quantity"], "0.060")
        self.assertEqual(exp_std["rows"][2]["line_total"], "30.00")
        self.assertEqual(exp_std["kit_total"], "1230.00")

        # Підміна затверджувача на повільний (1700 грн/л -> 0.300 * 1700 = 510.00 -> разом 1260.00 грн)
        exp_override = expand_material_recipe(
            self.clear,
            Decimal("0.600"),
            recipe=recipe_std,
            overrides={comp_hard.pk: self.hardener_slow.pk},
        )
        self.assertEqual(exp_override["rows"][1]["material_id"], self.hardener_slow.pk)
        self.assertEqual(exp_override["rows"][1]["line_total"], "510.00")
        self.assertEqual(exp_override["kit_total"], "1260.00")

        # Без recipe обирається актуальний default (recipe_alt)
        exp_def = expand_material_recipe(self.clear, Decimal("1.000"))
        self.assertEqual(exp_def["recipe_id"], recipe_alt.pk)
        self.assertEqual(exp_def["rows"][1]["quantity"], "0.500")
        self.assertEqual(exp_def["rows"][2]["quantity"], "0.200")

    def test_write_off_storage_quantities_deducts_separate_skus_and_checks_stock(self):
        # Нестача на складі блокує все списання атомарно
        with self.assertRaises(ValidationError):
            write_off_storage_quantities(
                {
                    self.clear.pk: Decimal("1.000"),
                    self.hardener_fast.pk: Decimal("99.000"),
                }
            )
        self.clear.refresh_from_db()
        self.assertEqual(self.clear.quantity, Decimal("10.000"))

        res = write_off_storage_quantities(
            {
                self.clear.pk: Decimal("0.600"),
                self.hardener_fast.pk: Decimal("0.300"),
                self.reducer.pk: Decimal("0.060"),
            }
        )
        self.assertEqual(len(res), 3)
        self.clear.refresh_from_db()
        self.hardener_fast.refresh_from_db()
        self.reducer.refresh_from_db()
        self.assertEqual(self.clear.quantity, Decimal("9.400"))
        self.assertEqual(self.hardener_fast.quantity, Decimal("4.700"))
        self.assertEqual(self.reducer.quantity, Decimal("7.940"))


class SeedBaslacStoragePriceListTests(TestCase):
    def test_seed_baslac_storage_materials_calculates_uah_with_discount_and_is_idempotent(self):
        out = StringIO()
        call_command("seed_baslac_storage_materials", stdout=out)
        self.assertIn("додано=59", out.getvalue())

        baslac_mats = Material.objects.filter(brand__name__iexact="baslac")
        self.assertEqual(baslac_mats.count(), 59)

        # 40-10 1л (дилер 21.48 євро/л): 21.48 * 48 * 0.85 = 876.384 -> 876.38 грн/л
        lac_1l = Material.objects.get(article="BAS-40-10-1L")
        self.assertEqual(lac_1l.unit, "l")
        self.assertEqual(lac_1l.price_per_unit, Decimal("876.38"))
        # 40-10 5л (дилер 20.02 євро/л): 20.02 * 48 * 0.85 = 816.816 -> 816.82 грн/л
        lac_5l = Material.objects.get(article="BAS-40-10-5L")
        self.assertEqual(lac_5l.unit, "l")
        self.assertEqual(lac_5l.price_per_unit, Decimal("816.82"))
        # 40-620 0,75л (дилер 31.16 за 0.75л): (31.16 / 0.75) * 48 * 0.85 = 1695.104 -> 1695.10 грн/л
        lac_mat = Material.objects.get(article="BAS-40-620-0.75L")
        self.assertEqual(lac_mat.unit, "l")
        self.assertEqual(lac_mat.price_per_unit, Decimal("1695.10"))
        # 27-10 0,9л (дилер 25.74 за 0.9л): (25.74 / 0.9) * 48 * 0.85 = 1166.88 грн/л
        primer_etch = Material.objects.get(article="BAS-27-10-0.9L")
        self.assertEqual(primer_etch.unit, "l")
        self.assertEqual(primer_etch.price_per_unit, Decimal("1166.88"))
        # 12-20 Шпатлівка (дилер 12.90 євро/кг): 12.90 * 48 * 0.85 = 526.32 грн/кг
        putty = Material.objects.get(article="BAS-12-20-1.5KG")
        self.assertEqual(putty.unit, "kg")
        self.assertEqual(putty.price_per_unit, Decimal("526.32"))
        # 56-20 (дилер 3.04 євро/шт): 3.04 * 48 * 0.85 = 124.032 -> 124.03 грн/шт
        putty_hard = Material.objects.get(article="BAS-56-20-1PCS")
        self.assertEqual(putty_hard.unit, "pcs")
        self.assertEqual(putty_hard.price_per_unit, Decimal("124.03"))
        # 70-10 Очищувач 5л (дилер 7.26 євро/л): 7.26 * 48 * 0.85 = 296.208 -> 296.21 грн/л
        cleaner_5l = Material.objects.get(article="BAS-70-10-5L")
        self.assertEqual(cleaner_5l.unit, "l")
        self.assertEqual(cleaner_5l.price_per_unit, Decimal("296.21"))
        self.assertEqual(cleaner_5l.category.slug, "ochyshchuvachi")

        # Повторний запуск зберігає залишки на складі
        lac_1l.quantity = Decimal("3.000")
        lac_1l.save(update_fields=["quantity"])
        out2 = StringIO()
        call_command("seed_baslac_storage_materials", stdout=out2)
        self.assertIn("додано=0, оновлено=59", out2.getvalue())
        lac_1l.refresh_from_db()
        self.assertEqual(lac_1l.quantity, Decimal("3.000"))
