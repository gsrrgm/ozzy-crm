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
from invoce.validators import normalize_license_plate, validate_license_plate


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
