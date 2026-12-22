import json
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from directory.models import (
    BodyElement,
    CarClass,
    Location,
    Operation,
    OperationCategory,
    OperationModifier,
)
from finance.forms import PriceMatrixForm
from finance.models import MatrixPrice
from finance.utils import calculate_order_jobs, get_matrix_price
from invoce.models import Car, Client, Order, OrderOperation
from invoce.validators import (
    normalize_license_plate,
    normalize_vin,
    validate_license_plate,
    validate_vin,
)


class InvoceAuthAndConstructorTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="master", password="secret123")
        self.car_class = CarClass.objects.create(name="C")
        self.client_obj = Client.objects.create(
            first_name="Іван", last_name="Петренко", phone="+380501112233"
        )
        self.car = Car.objects.create(
            license_plate="AA1111BB",
            brand="Toyota",
            model="Camry",
            car_class=self.car_class,
            owner=self.client_obj,
        )
        self.order = Order.objects.create(client=self.client_obj, car=self.car)
        self.loc_left = Location.objects.create(name="Ліва")
        self.loc_right = Location.objects.create(name="Права")
        self.door = BodyElement.objects.create(name="Двері")
        self.door.default_locations.add(self.loc_left, self.loc_right)
        self.hood = BodyElement.objects.create(name="Капот")
        self.category = OperationCategory.objects.create(name="Малярка")
        self.operation = Operation.objects.create(
            name="Фарбування", category=self.category
        )
        self.mod_triple = OperationModifier.objects.create(name="Тришарове")
        self.operation.default_modifiers.add(self.mod_triple)

    def test_invoce_pages_require_login(self):
        protected_urls = [
            reverse("invoce:invoce_list"),
            reverse("invoce:invoce_create"),
            reverse("invoce:invoce_detail", args=[self.order.pk]),
            reverse("invoce:invoce_edit", args=[self.order.pk]),
            reverse("invoce:order_constructor", args=[self.order.pk]),
        ]
        auth_url = reverse("users:auth_page")
        for url in protected_urls:
            response = self.client.get(url)
            self.assertRedirects(response, f"{auth_url}?next={url}")

    def test_api_add_works_requires_login_json(self):
        url = reverse("invoce:api_add_works", args=[self.order.pk])
        response = self.client.post(
            url,
            data=json.dumps({"items": []}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)

    def test_same_part_different_locations_allowed_and_same_location_deduplicated(self):
        self.client.force_login(self.user)
        url = reverse("invoce:api_add_works", args=[self.order.pk])

        # 1. Додаємо Двері (Ліва), Двері (Права) та Капот (без локації)
        resp1 = self.client.post(
            url,
            data=json.dumps(
                {
                    "items": [
                        {
                            "part_id": self.door.pk,
                            "location_id": self.loc_left.pk,
                            "operation_id": self.operation.pk,
                            "modifier_id": None,
                        },
                        {
                            "part_id": self.door.pk,
                            "location_id": self.loc_right.pk,
                            "operation_id": self.operation.pk,
                            "modifier_id": None,
                        },
                        {
                            "part_id": self.hood.pk,
                            "location_id": None,
                            "operation_id": self.operation.pk,
                            "modifier_id": None,
                        },
                    ],
                    "sync": True,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(resp1.status_code, 200)
        self.assertEqual(OrderOperation.objects.filter(order=self.order).count(), 3)

        # 2. Змінюємо модифікатор для Двері (Ліва) на Тришарове — дубль не створюється
        resp2 = self.client.post(
            url,
            data=json.dumps(
                {
                    "items": [
                        {
                            "part_id": self.door.pk,
                            "location_id": self.loc_left.pk,
                            "operation_id": self.operation.pk,
                            "modifier_id": self.mod_triple.pk,
                        },
                        {
                            "part_id": self.door.pk,
                            "location_id": self.loc_right.pk,
                            "operation_id": self.operation.pk,
                            "modifier_id": None,
                        },
                        {
                            "part_id": self.hood.pk,
                            "location_id": None,
                            "operation_id": self.operation.pk,
                            "modifier_id": None,
                        },
                    ],
                    "sync": True,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(resp2.status_code, 200)
        jobs = OrderOperation.objects.filter(order=self.order)
        self.assertEqual(jobs.count(), 3)
        left_door_job = jobs.get(body_element=self.door, location=self.loc_left)
        self.assertEqual(left_door_job.modifier, self.mod_triple)

    def test_constructor_renders_static_location_zones_with_default_parts(self):
        self.client.force_login(self.user)
        loc_front = Location.objects.create(name="Передня частина")
        self.hood.default_locations.add(loc_front)

        url = reverse("invoce:order_constructor", args=[self.order.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        zones = response.context["location_zones"]
        self.assertIn(loc_front, zones["top"])
        self.assertIn(self.loc_left, zones["left"])
        self.assertIn(self.loc_right, zones["right"])
        self.assertContains(response, f'id="part_{self.door.pk}_loc_{self.loc_left.pk}"')
        self.assertContains(response, f'id="part_{self.door.pk}_loc_{self.loc_right.pk}"')
        self.assertContains(response, f'id="part_{self.hood.pk}_loc_{loc_front.pk}"')


class LicensePlateValidatorTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="master", password="secret123")
        self.car_class = CarClass.objects.create(name="C")
        self.client_obj = Client.objects.create(
            first_name="Олег", last_name="Коваль", phone="+380670001122"
        )

    def test_valid_plates_are_normalized(self):
        self.assertEqual(validate_license_plate("aa 1111 bb"), "AA1111BB")
        self.assertEqual(validate_license_plate("аа 1111 вв"), "AA1111BB")
        self.assertEqual(validate_license_plate("кі-2345-от"), "KI2345OT")
        self.assertEqual(validate_license_plate("ka1234za"), "KA1234ZA")
        self.assertEqual(normalize_license_plate("  се 9999 нх "), "CE9999HX")

    def test_invalid_plates_raise_validation_error(self):
        for bad_plate in ["", "   ", "AA111BB", "1111AA", "AA111122", "AA1111B1"]:
            with self.assertRaises(ValidationError):
                validate_license_plate(bad_plate)

        with self.assertRaises(ValidationError) as ctx:
            validate_license_plate("АБ1111ВВ")
        self.assertIn("Б", str(ctx.exception))

    def test_car_model_full_clean_normalizes_and_validates(self):
        car = Car(
            license_plate="аа 5555 вв",
            brand="BMW",
            model="X5",
            car_class=self.car_class,
            owner=self.client_obj,
        )
        car.full_clean()
        self.assertEqual(car.license_plate, "AA5555BB")

        invalid_car = Car(
            license_plate="INVALID",
            brand="BMW",
            model="X5",
            car_class=self.car_class,
            owner=self.client_obj,
        )
        with self.assertRaises(ValidationError) as ctx:
            invalid_car.full_clean()
        self.assertIn("license_plate", ctx.exception.message_dict)

    def test_invoce_create_validates_and_normalizes_license_plate(self):
        self.client.force_login(self.user)
        url = reverse("invoce:invoce_create")

        bad_resp = self.client.post(
            url,
            data={
                "first_name": "Олег",
                "last_name": "Коваль",
                "phone": "+380671234567",
                "brand": "Audi",
                "model": "A4",
                "license_plate": "АБ 1234 ВВ",
                "car_class": self.car_class.pk,
                "description": "Подряпина бампера",
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertIn("plate_error", bad_resp.context)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(Car.objects.count(), 0)

        good_resp = self.client.post(
            url,
            data={
                "first_name": "Олег",
                "last_name": "Коваль",
                "phone": "+380671234567",
                "brand": "Audi",
                "model": "A4",
                "license_plate": "аа 7777 вв",
                "car_class": self.car_class.pk,
                "description": "Подряпина бампера",
            },
        )
        self.assertEqual(good_resp.status_code, 302)
        self.assertEqual(Car.objects.count(), 1)
        self.assertEqual(Car.objects.first().license_plate, "AA7777BB")
        self.assertEqual(Order.objects.count(), 1)


class CarLookupTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="master", password="secret123")
        self.car_class = CarClass.objects.create(name="D")
        self.owner = Client.objects.create(
            first_name="Іван", last_name="Мельник", phone="+380501112233"
        )
        self.car = Car.objects.create(
            license_plate="AA1111BB",
            brand="Toyota",
            model="Camry",
            year=2021,
            color="Чорний",
            vin="JTNB11HK103000001",
            car_class=self.car_class,
            owner=self.owner,
        )
        self.url = reverse("invoce:api_car_lookup")

    def test_lookup_requires_authentication(self):
        resp = self.client.get(self.url, {"plate": "AA1111BB"})
        self.assertEqual(resp.status_code, 401)

    def test_lookup_invalid_plate_returns_400(self):
        self.client.force_login(self.user)
        resp = self.client.get(self.url, {"plate": "АБ123"})
        self.assertEqual(resp.status_code, 400)
        self.assertIn("error", resp.json())

    def test_lookup_finds_car_and_client_in_local_db_with_cyrillic_input(self):
        self.client.force_login(self.user)
        resp = self.client.get(self.url, {"plate": "аа 1111 вв"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["found"])
        self.assertEqual(data["source"], "local_db")
        self.assertEqual(data["license_plate"], "AA1111BB")
        self.assertEqual(data["car"]["brand"], "Toyota")
        self.assertEqual(data["car"]["model"], "Camry")
        self.assertEqual(data["car"]["car_class_id"], self.car_class.pk)
        self.assertEqual(data["client"]["first_name"], "Іван")
        self.assertEqual(data["client"]["last_name"], "Мельник")
        self.assertEqual(data["client"]["phone"], "+380501112233")

    @override_settings(BAZA_GAI_API_KEY="", OPENDATABOT_API_KEY="")
    def test_lookup_miss_when_external_apis_unconfigured(self):
        self.client.force_login(self.user)
        resp = self.client.get(self.url, {"plate": "KA9999KC"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertFalse(data["found"])
        self.assertEqual(data["source"], "not_found")
        self.assertFalse(data["external_configured"])

    @override_settings(BAZA_GAI_API_KEY="test-baza-key", OPENDATABOT_API_KEY="")
    @patch("invoce.lookup._http_get_json")
    def test_lookup_falls_back_to_baza_gai_api(self, mock_http_get):
        mock_http_get.return_value = (
            200,
            {
                "vendor": "VOLKSWAGEN",
                "model": "PASSAT",
                "model_year": 2019,
                "color": {"ua": "сірий"},
                "vin": "WVWZZZ3CZKE000001",
            },
        )
        self.client.force_login(self.user)
        resp = self.client.get(self.url, {"plate": "ka 2222 xc"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["found"])
        self.assertEqual(data["source"], "baza_gai")
        self.assertEqual(data["car"]["brand"], "Volkswagen")
        self.assertEqual(data["car"]["model"], "Passat")
        self.assertEqual(data["car"]["year"], 2019)
        self.assertEqual(data["car"]["color"], "сірий")
        self.assertIsNone(data["client"])

    @override_settings(BAZA_GAI_API_KEY="", OPENDATABOT_API_KEY="test-odb-key")
    @patch("invoce.lookup._http_get_json")
    def test_lookup_falls_back_to_opendatabot_api(self, mock_http_get):
        mock_http_get.return_value = (
            200,
            {
                "success": True,
                "data": {
                    "vehicle": {
                        "brand": "BMW",
                        "model": "BMW X5",
                        "year": 2020,
                        "color": "білий",
                    }
                },
            },
        )
        self.client.force_login(self.user)
        resp = self.client.get(self.url, {"plate": "BC3333AA"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["found"])
        self.assertEqual(data["source"], "opendatabot")
        self.assertEqual(data["car"]["brand"], "BMW")
        self.assertEqual(data["car"]["model"], "X5")

    @override_settings(BAZA_GAI_API_KEY="test-baza-key", OPENDATABOT_API_KEY="")
    @patch("invoce.lookup._http_get_json", side_effect=TimeoutError("timed out"))
    def test_lookup_handles_external_timeout_gracefully(self, _mock_http_get):
        self.client.force_login(self.user)
        resp = self.client.get(self.url, {"plate": "KA9999KC"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertFalse(data["found"])
        self.assertTrue(data["external_configured"])
        self.assertIn("timed out", data["external_error"])

    @override_settings(BAZA_GAI_API_KEY="", OPENDATABOT_API_KEY="")
    def test_check_car_lookup_management_command(self):
        out = StringIO()
        call_command("check_car_lookup", "аа 1111 вв", stdout=out)
        output = out.getvalue()
        self.assertIn("Baza-GAI API: ключ не задано", output)
        self.assertIn("Нормалізований номер: AA1111BB", output)
        self.assertIn("Toyota Camry", output)


class OperationModifierM2MAndDefaultTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="master2", password="secret123")
        self.car_class = CarClass.objects.create(name="C")
        self.client_obj = Client.objects.create(
            first_name="Петро", last_name="Іванов", phone="+380509998877"
        )
        self.car = Car.objects.create(
            license_plate="KA1111AA",
            brand="Mazda",
            model="6",
            car_class=self.car_class,
            owner=self.client_obj,
        )
        self.order = Order.objects.create(client=self.client_obj, car=self.car)
        self.hood = BodyElement.objects.create(name="Капот")
        self.category = OperationCategory.objects.create(name="Малярка")
        self.operation = Operation.objects.create(name="Фарбування", category=self.category)
        self.standard_mod = OperationModifier.get_default()
        self.triple_mod = OperationModifier.objects.create(name="Перламутр")
        self.operation.default_modifiers.add(self.triple_mod)

    def test_for_operation_includes_standard_first_and_m2m_modifiers(self):
        mods = OperationModifier.for_operation(self.operation.pk)
        self.assertEqual([m.name for m in mods], ["Стандарт", "Перламутр"])

        op_without_mods = Operation.objects.create(name="Полірування", category=self.category)
        self.assertEqual(
            [m.name for m in OperationModifier.for_operation(op_without_mods.pk)],
            ["Стандарт"],
        )

    def test_calculations_use_standard_modifier_by_default(self):
        MatrixPrice.objects.create(
            car_class=self.car_class,
            element_item=self.hood,
            operation=self.operation,
            operation_modifier=self.standard_mod,
            price=Decimal("10000.00"),
        )
        MatrixPrice.objects.create(
            car_class=self.car_class,
            element_item=self.hood,
            operation=self.operation,
            operation_modifier=self.triple_mod,
            price=Decimal("14000.00"),
        )

        # Без передачі модифікатора береться ціна «Стандарт»
        self.assertEqual(
            get_matrix_price(self.car_class, self.hood, self.operation),
            Decimal("10000.00"),
        )

        # Навіть якщо в роботі modifier=None, розрахунок іде за «Стандарт»
        job_null = OrderOperation.objects.create(
            order=self.order,
            operation=self.operation,
            body_element=self.hood,
            modifier=None,
        )
        jobs_with_prices, total = calculate_order_jobs(self.order)
        self.assertEqual(len(jobs_with_prices), 1)
        self.assertEqual(jobs_with_prices[0]["price"], Decimal("10000.00"))
        self.assertEqual(total, Decimal("10000.00"))

        job_null.modifier = self.triple_mod
        job_null.save()
        _, total_triple = calculate_order_jobs(self.order)
        self.assertEqual(total_triple, Decimal("14000.00"))

    def test_constructor_and_api_default_to_standard_modifier(self):
        self.client.force_login(self.user)

        constructor_resp = self.client.get(
            reverse("invoce:order_constructor", args=[self.order.pk])
        )
        self.assertEqual(constructor_resp.status_code, 200)
        self.assertEqual(constructor_resp.context["default_modifier_id"], self.standard_mod.pk)
        mods_map = constructor_resp.context["operation_modifiers_map"]
        self.assertEqual(
            [m["name"] for m in mods_map[str(self.operation.pk)]],
            ["Стандарт", "Перламутр"],
        )

        # Збереження без modifier_id проставляє «Стандарт» за замовчуванням
        api_resp = self.client.post(
            reverse("invoce:api_add_works", args=[self.order.pk]),
            data=json.dumps(
                {
                    "items": [
                        {
                            "part_id": self.hood.pk,
                            "location_id": None,
                            "operation_id": self.operation.pk,
                            "modifier_id": None,
                        }
                    ],
                    "sync": True,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(api_resp.status_code, 200)
        saved_job = OrderOperation.objects.get(order=self.order)
        self.assertEqual(saved_job.modifier, self.standard_mod)

    def test_price_matrix_form_includes_standard_and_assigned_modifiers(self):
        form = PriceMatrixForm(op_id=self.operation.pk)
        self.assertIn(f"price_{self.car_class.pk}_{self.standard_mod.pk}", form.fields)
        self.assertIn(f"price_{self.car_class.pk}_{self.triple_mod.pk}", form.fields)


class CategoryBodyElementM2MAndConstructorLayoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="master3", password="secret123")
        self.car_class = CarClass.objects.create(name="C")
        self.client_obj = Client.objects.create(
            first_name="Олена", last_name="Савчук", phone="+380671112233"
        )
        self.car = Car.objects.create(
            license_plate="AA2222CC",
            brand="Honda",
            model="Civic",
            car_class=self.car_class,
            owner=self.client_obj,
        )
        self.order = Order.objects.create(client=self.client_obj, car=self.car)
        self.loc_front = Location.objects.create(name="Перед")
        self.hood = BodyElement.objects.create(name="Капот")
        self.hood.default_locations.add(self.loc_front)
        self.door = BodyElement.objects.create(name="Двері")
        self.door.default_locations.add(self.loc_front)

        self.cat_paint = OperationCategory.objects.create(name="Малярні роботи")
        self.cat_parts = OperationCategory.objects.create(name="Запчастини")
        self.cat_paint.body_elements.add(self.hood, self.door)
        self.cat_parts.body_elements.add(self.hood)

        self.op_paint = Operation.objects.create(name="Фарбування", category=self.cat_paint)

    def test_category_body_elements_m2m_filters_rendered_parts(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("invoce:order_constructor", args=[self.order.pk]))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")

        # Блок робіт іде першим, деталі — другим
        self.assertLess(html.index("1. Оберіть роботи"), html.index("2. Оберіть деталі"))
        self.assertIn('id="works-category-filter"', html)
        self.assertIn('id="preview-category-filter"', html)
        self.assertIn('id="add-to-preview-btn"', html)
        self.assertIn("Зберегти все до наряду", html)
        self.assertNotIn("row-modifier", html)
        self.assertNotIn("ozzy-cat-pill", html)
        self.assertNotIn('id="preview-part-search"', html)
        self.assertNotIn('id="preview-work-search"', html)
        self.assertNotIn('id="preview-location-filter"', html)

        # Капот прив'язаний до обох категорій, Двері — лише до Малярних робіт
        self.assertIn(f",{self.cat_paint.pk},,{self.cat_parts.pk},", html)
        self.assertIn(f'data-category-ids=",{self.cat_paint.pk},"', html)
        self.assertNotIn(f'data-category-ids=",{self.cat_parts.pk},"', html)

    def test_directory_admin_bodyelement_and_category_inline_config(self):
        from django.contrib import admin
        from directory.admin import BodyElementCategoryInline

        be_admin = admin.site._registry[BodyElement]
        cat_admin = admin.site._registry[OperationCategory]

        self.assertIn("categories", be_admin.filter_horizontal)
        self.assertIn("default_locations", be_admin.filter_horizontal)
        self.assertIn(BodyElementCategoryInline, cat_admin.inlines)
        self.assertIs(BodyElementCategoryInline.model, BodyElement.categories.through)
        self.assertIn("bodyelement", BodyElementCategoryInline.autocomplete_fields)

        superuser = User.objects.create_superuser("admin_test", "a@test.com", "secret123")
        self.client.force_login(superuser)
        be_resp = self.client.get(reverse("admin:directory_bodyelement_change", args=[self.hood.pk]))
        self.assertEqual(be_resp.status_code, 200)
        cat_resp = self.client.get(reverse("admin:directory_operationcategory_change", args=[self.cat_paint.pk]))
        self.assertEqual(cat_resp.status_code, 200)

    def test_invoce_detail_groups_jobs_by_operation_with_parts_and_locations(self):
        self.client.force_login(self.user)
        loc_side = Location.objects.create(name="Ліва")
        OrderOperation.objects.create(
            order=self.order,
            operation=self.op_paint,
            body_element=self.hood,
            location=self.loc_front,
        )
        OrderOperation.objects.create(
            order=self.order,
            operation=self.op_paint,
            body_element=self.door,
            location=loc_side,
        )

        resp = self.client.get(reverse("invoce:invoce_detail", args=[self.order.pk]))
        self.assertEqual(resp.status_code, 200)
        grouped = resp.context["grouped_jobs"]
        self.assertEqual(len(grouped), 1)
        self.assertEqual(grouped[0]["operation"], self.op_paint)
        self.assertEqual(len(grouped[0]["jobs"]), 2)
        self.assertContains(resp, "Робіт: 1 · Деталей: 2")
        self.assertContains(resp, "Деталей: 2")
        self.assertContains(resp, self.hood.name)
        self.assertContains(resp, self.loc_front.name)
        self.assertContains(resp, self.door.name)
        self.assertContains(resp, loc_side.name)
        self.assertNotContains(resp, "ozzy-mod-pill is-custom")
        self.assertNotContains(resp, ">Стандарт<")
        self.assertNotContains(resp, self.cat_paint.name)


class VinValidatorAndLookupTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="master4", password="secret123")
        self.car_class = CarClass.objects.create(name="C")
        self.owner = Client.objects.create(
            first_name="Тарас", last_name="Шевченко", phone="+380673334455"
        )
        self.car = Car.objects.create(
            license_plate="KA5555AA",
            vin="1HGCM82633A004352",
            brand="Honda",
            model="Accord",
            year=2003,
            engine_volume="2.4 л",
            color="Сірий",
            car_class=self.car_class,
            owner=self.owner,
        )
        self.url = reverse("invoce:api_car_lookup")

    def test_vin_validation_and_normalization(self):
        self.assertEqual(validate_vin(" 1hgcm-82633-a004352 "), "1HGCM82633A004352")
        self.assertEqual(normalize_vin("wvwzzz 3czke000001"), "WVWZZZ3CZKE000001")

        for bad_vin in ["", "SHORT", "1HGCM82633I004352", "1HGCM82633O004352", "1HGCM82633Q004352", "1НGCM82633A004352"]:
            with self.assertRaises(ValidationError):
                validate_vin(bad_vin)

    def test_lookup_prioritizes_vin_over_plate_and_finds_local_car(self):
        self.client.force_login(self.user)
        # Передаємо одночасно VIN і неіснуючий номер — пріоритет має VIN
        resp = self.client.get(
            self.url,
            {"vin": "1hgcm82633a004352", "plate": "KA9999ZZ"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["found"])
        self.assertEqual(data["matched_by"], "vin")
        self.assertEqual(data["source"], "local_db")
        self.assertEqual(data["license_plate"], "KA5555AA")
        self.assertEqual(data["car"]["brand"], "Honda")
        self.assertEqual(data["car"]["model"], "Accord")
        self.assertEqual(data["car"]["year"], 2003)
        self.assertEqual(data["car"]["engine_volume"], "2.4 л")
        self.assertEqual(data["car"]["color"], "Сірий")
        self.assertEqual(data["car"]["car_class_id"], self.car_class.pk)
        self.assertEqual(data["client"]["first_name"], "Тарас")

    @override_settings(BAZA_GAI_API_KEY="", OPENDATABOT_API_KEY="", NHTSA_VIN_ENABLED=True)
    @patch("invoce.lookup._http_get_json")
    def test_lookup_vin_falls_back_to_nhtsa_vpic_api(self, mock_http_get):
        class_de = CarClass.objects.create(name="D/E", descr="Бізнес")
        mock_http_get.return_value = (
            200,
            {
                "Count": 1,
                "Results": [
                    {
                        "Make": "TOYOTA",
                        "Model": "Camry",
                        "ModelYear": "2020",
                        "DisplacementL": "2.5",
                        "BodyClass": "Sedan/Saloon",
                    }
                ],
            },
        )
        self.client.force_login(self.user)
        resp = self.client.get(self.url, {"vin": "4T1B11HK5LU000001"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["found"])
        self.assertEqual(data["matched_by"], "vin")
        self.assertEqual(data["source"], "nhtsa_vpic")
        self.assertEqual(data["car"]["brand"], "Toyota")
        self.assertEqual(data["car"]["model"], "Camry")
        self.assertEqual(data["car"]["year"], 2020)
        self.assertEqual(data["car"]["engine_volume"], "2.5 л")
        self.assertEqual(data["car"]["car_class_id"], class_de.pk)
        self.assertIsNone(data["client"])

    @override_settings(BAZA_GAI_API_KEY="baza-key", OPENDATABOT_API_KEY="", NHTSA_VIN_ENABLED=False)
    @patch("invoce.lookup._http_get_json")
    def test_lookup_vin_falls_back_to_baza_gai(self, mock_http_get):
        class_suv_large = CarClass.objects.create(name="SUV Large", descr="Позашляховик")
        mock_http_get.return_value = (
            200,
            {
                "vendor": "BMW",
                "model": "X5",
                "model_year": 2021,
                "capacity": 2993,
                "color": {"ua": "чорний"},
                "digits": "AA7777KK",
                "vin": "WBACR610509A00001",
            },
        )
        self.client.force_login(self.user)
        resp = self.client.get(self.url, {"vin": "wbacr610509a00001"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["found"])
        self.assertEqual(data["source"], "baza_gai")
        self.assertEqual(data["license_plate"], "AA7777KK")
        self.assertEqual(data["car"]["brand"], "BMW")
        self.assertEqual(data["car"]["model"], "X5")
        self.assertEqual(data["car"]["engine_volume"], "3.0 л")
        self.assertEqual(data["car"]["color"], "чорний")
        self.assertEqual(data["car"]["car_class_id"], class_suv_large.pk)

    def test_invoce_create_validates_and_saves_vin(self):
        self.client.force_login(self.user)
        create_url = reverse("invoce:invoce_create")

        bad_resp = self.client.post(
            create_url,
            data={
                "first_name": "Андрій",
                "last_name": "Бойко",
                "phone": "+380679990011",
                "brand": "Mazda",
                "model": "CX-5",
                "license_plate": "BC1234AA",
                "vin": "BAD_VIN",
                "car_class": self.car_class.pk,
                "description": "",
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertIn("vin_error", bad_resp.context)
        self.assertFalse(Car.objects.filter(license_plate="BC1234AA").exists())

        good_resp = self.client.post(
            create_url,
            data={
                "first_name": "Андрій",
                "last_name": "Бойко",
                "phone": "+380679990011",
                "brand": "Mazda",
                "model": "CX-5",
                "license_plate": "BC1234AA",
                "vin": " jm3kfbdl9k0000001 ",
                "year": "2019",
                "engine_volume": "2.5 л",
                "color": "Червоний",
                "car_class": self.car_class.pk,
                "description": "",
            },
        )
        self.assertEqual(good_resp.status_code, 302)
        created_car = Car.objects.get(license_plate="BC1234AA")
        self.assertEqual(created_car.vin, "JM3KFBDL9K0000001")
        self.assertEqual(created_car.year, 2019)
        self.assertEqual(created_car.engine_volume, "2.5 л")
        self.assertEqual(created_car.color, "Червоний")

        detail_resp = self.client.get(good_resp.url)
        self.assertContains(detail_resp, "2.5 л")
        self.assertContains(detail_resp, "Червоний")
        self.assertContains(detail_resp, "2019")

    @override_settings(BAZA_GAI_API_KEY="", OPENDATABOT_API_KEY="", NHTSA_VIN_ENABLED=True)
    @patch("invoce.lookup._http_get_json")
    def test_lookup_european_vin_falls_back_to_wmi_and_vds_decoder(self, mock_http_get):
        mock_http_get.return_value = (200, {"Results": [{"Make": "", "Model": "", "ModelYear": ""}]})
        self.client.force_login(self.user)
        resp = self.client.get(self.url, {"vin": "TMBJF73T8C9000001"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["found"])
        self.assertEqual(data["source"], "vin_wmi")
        self.assertEqual(data["car"]["brand"], "Skoda")
        self.assertEqual(data["car"]["model"], "Superb")
        self.assertEqual(data["car"]["year"], 2012)


class EditableConstructorPriceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="master5", password="secret123")
        self.car_class = CarClass.objects.create(name="C")
        self.client_obj = Client.objects.create(
            first_name="Ігор", last_name="Савко", phone="+380501234567"
        )
        self.car = Car.objects.create(
            license_plate="AA8888BB",
            brand="Toyota",
            model="Corolla",
            car_class=self.car_class,
            owner=self.client_obj,
        )
        self.order = Order.objects.create(client=self.client_obj, car=self.car)
        self.hood = BodyElement.objects.create(name="Капот")
        self.cat = OperationCategory.objects.create(name="Малярка")
        self.op = Operation.objects.create(name="Фарбування", category=self.cat)
        self.std_mod = OperationModifier.get_default()
        MatrixPrice.objects.create(
            car_class=self.car_class,
            element_item=self.hood,
            operation=self.op,
            operation_modifier=self.std_mod,
            price=Decimal("12000.00"),
        )

    def test_constructor_provides_integer_matrix_prices_and_stepper_controls(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("invoce:order_constructor", args=[self.order.pk]))
        self.assertEqual(resp.status_code, 200)
        prices_map = resp.context["matrix_prices_map"]
        self.assertEqual(prices_map[f"{self.op.pk}_{self.hood.pk}_{self.std_mod.pk}"], 12000)
        html = resp.content.decode("utf-8")
        self.assertIn('id="matrix-prices-data"', html)
        self.assertIn("price-minus-btn", html)
        self.assertIn("price-plus-btn", html)
        self.assertIn("row-price", html)

    def test_api_saves_and_updates_custom_integer_price_and_calculation_uses_it(self):
        self.client.force_login(self.user)
        api_url = reverse("invoce:api_add_works", args=[self.order.pk])

        # Зберігаємо роботу з відредагованою ціною 13500
        resp1 = self.client.post(
            api_url,
            data=json.dumps(
                {
                    "items": [
                        {
                            "part_id": self.hood.pk,
                            "location_id": None,
                            "operation_id": self.op.pk,
                            "modifier_id": self.std_mod.pk,
                            "price": 13500,
                        }
                    ],
                    "sync": True,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(resp1.status_code, 200)
        job = OrderOperation.objects.get(order=self.order)
        self.assertEqual(job.price, 13500)

        jobs_with_prices, total = calculate_order_jobs(self.order)
        self.assertEqual(jobs_with_prices[0]["price"], Decimal("13500"))
        self.assertEqual(total, Decimal("13500"))

        # Повторне відкриття конструктора підвантажує збережену ціну 13500
        cons_resp = self.client.get(reverse("invoce:order_constructor", args=[self.order.pk]))
        self.assertEqual(cons_resp.context["existing_items"][0]["price"], 13500)

        # Оновлення ціни на 12800
        resp2 = self.client.post(
            api_url,
            data=json.dumps(
                {
                    "items": [
                        {
                            "part_id": self.hood.pk,
                            "location_id": None,
                            "operation_id": self.op.pk,
                            "modifier_id": self.std_mod.pk,
                            "price": 12800,
                        }
                    ],
                    "sync": True,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(resp2.status_code, 200)
        job.refresh_from_db()
        self.assertEqual(job.price, 12800)

    def test_api_rejects_non_integer_or_negative_price(self):
        self.client.force_login(self.user)
        api_url = reverse("invoce:api_add_works", args=[self.order.pk])

        for bad_price in [1200.5, "1200.5", -100, "abc"]:
            resp = self.client.post(
                api_url,
                data=json.dumps(
                    {
                        "items": [
                            {
                                "part_id": self.hood.pk,
                                "location_id": None,
                                "operation_id": self.op.pk,
                                "modifier_id": self.std_mod.pk,
                                "price": bad_price,
                            }
                        ],
                        "sync": True,
                    }
                ),
                content_type="application/json",
            )
            self.assertEqual(resp.status_code, 400)


class OrderEditTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="master6", password="secret123")
        self.class_c = CarClass.objects.create(name="C")
        self.class_d = CarClass.objects.create(name="D/E")
        self.client_obj = Client.objects.create(
            first_name="Петро", last_name="Іваненко", phone="+380671110022"
        )
        self.other_client = Client.objects.create(
            first_name="Марія", last_name="Коваль", phone="+380509998877"
        )
        self.car = Car.objects.create(
            license_plate="AA1234BB",
            vin="1HGCM82633A004352",
            brand="Toyota",
            model="Corolla",
            year=2018,
            engine_volume="1.6 л",
            color="Білий",
            car_class=self.class_c,
            owner=self.client_obj,
        )
        self.other_car = Car.objects.create(
            license_plate="BC7777KK",
            vin="WVWZZZ3CZKE000001",
            brand="Volkswagen",
            model="Passat",
            car_class=self.class_d,
            owner=self.other_client,
        )
        self.order = Order.objects.create(
            client=self.client_obj,
            car=self.car,
            status="pending",
            stage="new",
            description="Подряпина на дверях",
        )
        self.edit_url = reverse("invoce:invoce_edit", args=[self.order.pk])

    def test_detail_links_to_edit_and_get_prefills_create_template(self):
        self.client.force_login(self.user)
        detail_resp = self.client.get(reverse("invoce:invoce_detail", args=[self.order.pk]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, self.edit_url)

        edit_resp = self.client.get(self.edit_url)
        self.assertEqual(edit_resp.status_code, 200)
        self.assertTemplateUsed(edit_resp, "invoce/invoce_create.html")
        self.assertTrue(edit_resp.context["is_edit"])
        form_data = edit_resp.context["form_data"]
        self.assertEqual(form_data["first_name"], "Петро")
        self.assertEqual(form_data["last_name"], "Іваненко")
        self.assertEqual(form_data["phone"], "+380671110022")
        self.assertEqual(form_data["license_plate"], "AA1234BB")
        self.assertEqual(form_data["vin"], "1HGCM82633A004352")
        self.assertEqual(form_data["brand"], "Toyota")
        self.assertEqual(form_data["model"], "Corolla")
        self.assertEqual(form_data["car_class"], str(self.class_c.pk))
        self.assertEqual(form_data["year"], "2018")
        self.assertEqual(form_data["engine_volume"], "1.6 л")
        self.assertEqual(form_data["color"], "Білий")
        self.assertEqual(form_data["status"], "pending")
        self.assertEqual(form_data["stage"], "new")
        self.assertContains(edit_resp, "Зберегти зміни")

    def test_post_edit_updates_client_car_status_and_stage(self):
        self.client.force_login(self.user)
        resp = self.client.post(
            self.edit_url,
            data={
                "first_name": "Петро-Оновлено",
                "last_name": "Іваненко-Тест",
                "phone": "+380671110099",
                "vin": "4T1B11HK5LU000001",
                "license_plate": "ка 4321 ав",
                "brand": "Toyota",
                "model": "Camry",
                "car_class": str(self.class_d.pk),
                "year": "2021",
                "engine_volume": "2.5 л",
                "color": "Чорний",
                "status": "done",
                "stage": "paint",
                "description": "Повне фарбування дверей",
            },
        )
        self.assertRedirects(resp, reverse("invoce:invoce_detail", args=[self.order.pk]))

        self.client_obj.refresh_from_db()
        self.car.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(self.client_obj.first_name, "Петро-Оновлено")
        self.assertEqual(self.client_obj.last_name, "Іваненко-Тест")
        self.assertEqual(self.client_obj.phone, "+380671110099")
        self.assertEqual(self.car.license_plate, "KA4321AB")
        self.assertEqual(self.car.vin, "4T1B11HK5LU000001")
        self.assertEqual(self.car.model, "Camry")
        self.assertEqual(self.car.car_class, self.class_d)
        self.assertEqual(self.car.year, 2021)
        self.assertEqual(self.car.engine_volume, "2.5 л")
        self.assertEqual(self.car.color, "Чорний")
        self.assertEqual(self.order.status, "done")
        self.assertEqual(self.order.stage, "paint")
        self.assertEqual(self.order.description, "Повне фарбування дверей")

    def test_post_edit_rejects_unique_conflicts_and_invalid_status(self):
        self.client.force_login(self.user)
        resp = self.client.post(
            self.edit_url,
            data={
                "first_name": "Петро",
                "last_name": "Іваненко",
                "phone": self.other_client.phone,
                "vin": self.other_car.vin,
                "license_plate": self.other_car.license_plate,
                "brand": "Toyota",
                "model": "Corolla",
                "car_class": str(self.class_c.pk),
                "status": "invalid_status",
                "stage": "new",
                "description": "",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("status_error", resp.context)

        # Перевіряємо конфлікти унікальності за коректного статусу
        conflict_resp = self.client.post(
            self.edit_url,
            data={
                "first_name": "Петро",
                "last_name": "Іваненко",
                "phone": self.other_client.phone,
                "vin": self.other_car.vin,
                "license_plate": self.other_car.license_plate,
                "brand": "Toyota",
                "model": "Corolla",
                "car_class": str(self.class_c.pk),
                "status": "pending",
                "stage": "new",
                "description": "",
            },
        )
        self.assertEqual(conflict_resp.status_code, 200)
        self.assertIn("phone_error", conflict_resp.context)
        self.assertIn("plate_error", conflict_resp.context)
        self.assertIn("vin_error", conflict_resp.context)

        self.client_obj.refresh_from_db()
        self.car.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(self.client_obj.phone, "+380671110022")
        self.assertEqual(self.car.license_plate, "AA1234BB")
        self.assertEqual(self.order.status, "pending")
