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
            reverse("invoce:paint_mixing"),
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
        self.op_plastic = Operation.objects.create(name="Ремонт пластику", category=self.cat_paint)
        self.bumper = BodyElement.objects.create(name="Бампер")
        self.bumper.default_locations.add(self.loc_front)

        # Прямий M2M-зв'язок Операція <-> Деталь
        self.op_paint.body_elements.add(self.hood, self.door)
        self.op_plastic.body_elements.add(self.bumper)

    def test_operation_body_elements_m2m_filters_rendered_parts(self):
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
        self.assertIn("Спочатку оберіть роботу у блоці 1", html)
        self.assertIn("getSelectedWorkIds", html)
        self.assertNotIn("row-modifier", html)
        self.assertNotIn("ozzy-cat-pill", html)
        self.assertNotIn('id="preview-part-search"', html)
        self.assertNotIn('id="preview-work-search"', html)
        self.assertNotIn('id="preview-location-filter"', html)

        # Деталі прив'язані до конкретних робіт (Капот/Двері -> Фарбування, Бампер -> Ремонт пластику)
        self.assertIn(f'data-operation-ids=",{self.op_paint.pk},"', html)
        self.assertIn(f'data-operation-ids=",{self.op_plastic.pk},"', html)
        self.assertNotIn(f'data-category-ids=",{self.cat_parts.pk},"', html)

    def test_directory_admin_bodyelement_and_category_inline_config(self):
        from django.contrib import admin
        from django.contrib.admin.widgets import FilteredSelectMultiple
        from directory.admin import BodyElementAdminForm, BodyElementCategoryInline

        be_admin = admin.site._registry[BodyElement]
        cat_admin = admin.site._registry[OperationCategory]
        op_admin = admin.site._registry[Operation]

        self.assertIn("body_elements", op_admin.filter_horizontal)
        self.assertIs(be_admin.form, BodyElementAdminForm)
        self.assertIsInstance(
            BodyElementAdminForm.base_fields["operations"].widget,
            FilteredSelectMultiple,
        )

        self.assertIn("categories", be_admin.filter_horizontal)
        self.assertIn("default_locations", be_admin.filter_horizontal)
        self.assertIn(BodyElementCategoryInline, cat_admin.inlines)
        self.assertIs(BodyElementCategoryInline.model, BodyElement.categories.through)
        self.assertIn("bodyelement", BodyElementCategoryInline.autocomplete_fields)

        superuser = User.objects.create_superuser("admin_test", "a@test.com", "secret123")
        self.client.force_login(superuser)
        be_resp = self.client.get(reverse("admin:directory_bodyelement_change", args=[self.hood.pk]))
        self.assertEqual(be_resp.status_code, 200)
        self.assertContains(be_resp, "SelectFilter2.js")
        self.assertContains(be_resp, "bodyelement_operations_filter.js")
        self.assertContains(be_resp, "data-operation-categories")
        self.assertContains(be_resp, 'class="selectfilter"')
        self.assertContains(be_resp, 'name="operations"')

        save_resp = self.client.post(
            reverse("admin:directory_bodyelement_change", args=[self.hood.pk]),
            {
                "name": self.hood.name,
                "default_locations": [self.loc_front.pk],
                "categories": [self.cat_paint.pk],
                "operations": [self.op_paint.pk, self.op_plastic.pk],
            },
        )
        self.assertEqual(save_resp.status_code, 302)
        self.assertEqual(
            set(self.hood.operations.values_list("pk", flat=True)),
            {self.op_paint.pk, self.op_plastic.pk},
        )

        cat_resp = self.client.get(reverse("admin:directory_operationcategory_change", args=[self.cat_paint.pk]))
        self.assertEqual(cat_resp.status_code, 200)
        op_resp = self.client.get(reverse("admin:directory_operation_change", args=[self.op_plastic.pk]))
        self.assertEqual(op_resp.status_code, 200)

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
        self.assertNotContains(resp, 'class="ozzy-count-pill"')
        self.assertContains(resp, "1.</span>" + self.hood.name)
        self.assertContains(resp, "2.</span>" + self.door.name)
        self.assertContains(resp, self.hood.name)
        self.assertContains(resp, self.loc_front.name)
        self.assertContains(resp, self.door.name)
        self.assertContains(resp, loc_side.name)
        self.assertNotContains(resp, "ozzy-mod-pill is-custom")
        self.assertNotContains(resp, ">Стандарт<")
        self.assertNotContains(resp, self.cat_paint.name)

        cons_resp = self.client.get(reverse("invoce:order_constructor", args=[self.order.pk]))
        self.assertEqual(cons_resp.status_code, 200)
        self.assertContains(cons_resp, "ozzy-part-num")
        self.assertNotContains(cons_resp, "countBadge.textContent = 'Деталей: 0'")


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


class NoPlateAndVinOnlyCarTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="master_bn", password="secret123")
        self.car_class = CarClass.objects.create(name="C")
        self.create_url = reverse("invoce:invoce_create")
        self.lookup_url = reverse("invoce:api_car_lookup")

    def test_bn_validation_allows_only_ukrainian_bn_with_vin(self):
        self.assertIsNone(validate_license_plate("БН", allow_no_plate=True))
        self.assertIsNone(validate_license_plate("  бн ", allow_no_plate=True))
        self.assertIsNone(validate_license_plate("", allow_no_plate=True))

        for bad in ["BN", "BH", "БH", "БН0000БН", "БН"]:
            with self.assertRaises(ValidationError):
                validate_license_plate(bad, allow_no_plate=(bad != "БН"))

    def test_multiple_us_cars_with_bn_or_empty_plate_do_not_overwrite_each_other(self):
        self.client.force_login(self.user)

        # Перше авто зі США — номер "БН"
        resp1 = self.client.post(
            self.create_url,
            data={
                "first_name": "Іван",
                "last_name": "Гнатюк",
                "phone": "+380671110001",
                "vin": "1FA6P8CF0H5000001",
                "license_plate": "БН",
                "brand": "Ford",
                "model": "Mustang",
                "year": "2017",
                "car_class": str(self.car_class.pk),
                "description": "США авто 1",
            },
        )
        self.assertEqual(resp1.status_code, 302)

        # Друге авто зі США — номер порожній (тільки за VIN)
        resp2 = self.client.post(
            self.create_url,
            data={
                "first_name": "Олег",
                "last_name": "Ткач",
                "phone": "+380671110002",
                "vin": "4T1B11HK5LU000002",
                "license_plate": "",
                "brand": "Toyota",
                "model": "Camry",
                "year": "2020",
                "car_class": str(self.car_class.pk),
                "description": "США авто 2",
            },
        )
        self.assertEqual(resp2.status_code, 302)

        # Третє авто зі США — теж "бн"
        resp3 = self.client.post(
            self.create_url,
            data={
                "first_name": "Сергій",
                "last_name": "Мороз",
                "phone": "+380671110003",
                "vin": "5YJ3E1EA1LF000003",
                "license_plate": "бн",
                "brand": "Tesla",
                "model": "Model 3",
                "year": "2020",
                "car_class": str(self.car_class.pk),
                "description": "США авто 3",
            },
        )
        self.assertEqual(resp3.status_code, 302)

        self.assertEqual(Car.objects.count(), 3)
        self.assertEqual(Order.objects.count(), 3)

        order1 = Order.objects.get(car__vin="1FA6P8CF0H5000001")
        order2 = Order.objects.get(car__vin="4T1B11HK5LU000002")
        order3 = Order.objects.get(car__vin="5YJ3E1EA1LF000003")

        self.assertEqual(order1.car.brand, "Ford")
        self.assertIsNone(order1.car.license_plate)
        self.assertEqual(order1.car.display_plate, "БН")

        self.assertEqual(order2.car.brand, "Toyota")
        self.assertIsNone(order2.car.license_plate)

        self.assertEqual(order3.car.brand, "Tesla")
        self.assertIsNone(order3.car.license_plate)

        # Пошук по VIN для безномерного авто повертає його дані з порожнім license_plate
        lookup_resp = self.client.get(self.lookup_url, {"vin": "1FA6P8CF0H5000001"})
        self.assertEqual(lookup_resp.status_code, 200)
        lookup_data = lookup_resp.json()
        self.assertTrue(lookup_data["found"])
        self.assertEqual(lookup_data["car"]["brand"], "Ford")
        self.assertEqual(lookup_data["license_plate"], "")

        # Пошук за текстом "БН" у полі номера підказує шукати за VIN
        bn_lookup_resp = self.client.get(self.lookup_url, {"plate": "БН"})
        self.assertEqual(bn_lookup_resp.status_code, 400)

        # Список і деталі наряду показують "БН" замість None
        list_resp = self.client.get(reverse("invoce:invoce_list"))
        self.assertContains(list_resp, "БН")
        self.assertNotContains(list_resp, ">None<")

        detail_resp = self.client.get(reverse("invoce:invoce_detail", args=[order1.pk]))
        self.assertContains(detail_resp, "БН")
        self.assertNotContains(detail_resp, ">None<")

        # Редагування безномерного наряду показує "БН" у формі
        edit_resp = self.client.get(reverse("invoce:invoce_edit", args=[order1.pk]))
        self.assertEqual(edit_resp.context["form_data"]["license_plate"], "БН")

    def test_rejects_bn_without_vin_and_prevents_overwriting_existing_plate_car(self):
        self.client.force_login(self.user)

        # "БН" або порожній номер без VIN відхиляється
        for bad_plate in ["БН", "BN", ""]:
            resp = self.client.post(
                self.create_url,
                data={
                    "first_name": "Іван",
                    "last_name": "Гнатюк",
                    "phone": "+380671110001",
                    "vin": "",
                    "license_plate": bad_plate,
                    "brand": "Ford",
                    "model": "Focus",
                    "car_class": str(self.car_class.pk),
                },
            )
            self.assertEqual(resp.status_code, 200)
            self.assertIn("plate_error", resp.context)
            self.assertEqual(Car.objects.count(), 0)

        # Створюємо авто з реальним номером і VIN_1
        self.client.post(
            self.create_url,
            data={
                "first_name": "Іван",
                "last_name": "Гнатюк",
                "phone": "+380671110001",
                "vin": "1FA6P8CF0H5000001",
                "license_plate": "AA 0000 AA",
                "brand": "Ford",
                "model": "Focus",
                "car_class": str(self.car_class.pk),
            },
        )
        # Спроба створити інше авто з тим же номером, але іншим VIN не перетирає перше авто!
        conflict_resp = self.client.post(
            self.create_url,
            data={
                "first_name": "Петро",
                "last_name": "Коваль",
                "phone": "+380672220002",
                "vin": "WVWZZZ3CZKE000002",
                "license_plate": "AA 0000 AA",
                "brand": "Volkswagen",
                "model": "Passat",
                "car_class": str(self.car_class.pk),
            },
        )
        self.assertEqual(conflict_resp.status_code, 200)
        self.assertIn("plate_error", conflict_resp.context)
        existing_car = Car.objects.get(license_plate="AA0000AA")
        self.assertEqual(existing_car.brand, "Ford")
        self.assertEqual(existing_car.vin, "1FA6P8CF0H5000001")


class PaintMixingCalculatorTests(TestCase):
    def setUp(self):
        from directory.models import PaintProduct

        self.user = User.objects.create_user(username="painter", password="secret123")
        self.clearcoat = PaintProduct.objects.create(
            code="T-40",
            name="Test 40-10 Лак HS",
            category="clearcoat",
            density_g_cm3=Decimal("1.000"),
        )
        self.hardener = PaintProduct.objects.create(
            code="T-50",
            name="Test 50-15 Затверджувач",
            category="hardener",
            density_g_cm3=Decimal("1.100"),
        )
        self.reducer = PaintProduct.objects.create(
            code="T-60",
            name="Test 60-20 Розріджувач",
            category="reducer",
            density_g_cm3=Decimal("0.850"),
        )
        self.unset_product = PaintProduct.objects.create(
            code="T-70",
            name="Test 70-30 Матуюча добавка",
            category="additive",
            density_g_cm3=Decimal("0.000"),
        )

    def test_seed_baslac_mixing_command_marks_zero_density_as_unset(self):
        from directory.models import MixingScheme, PaintProduct

        out = StringIO()
        call_command("seed_baslac_mixing", stdout=out)
        self.assertIn("baslac продукти:", out.getvalue())
        self.assertGreaterEqual(PaintProduct.objects.count(), 15)
        self.assertGreaterEqual(MixingScheme.objects.count(), 5)

        unset_item = PaintProduct.objects.get(code="70-30")
        self.assertIsNone(unset_item.density_g_cm3)
        self.assertFalse(unset_item.has_valid_density)

        primer_unset = PaintProduct.objects.get(code="20-12")
        self.assertIsNone(primer_unset.density_g_cm3)

    def test_volume_mode_splits_ml_and_calculates_grams_and_cumulative(self):
        from invoce.paint_mixing import calculate_paint_mix

        # Пропорція 100 : 50 : 10 (разом 160 часток) на 320 мл:
        # base = 200 мл * 1.000 = 200.0 г
        # hardener = 100 мл * 1.100 = 110.0 г
        # reducer = 20 мл * 0.850 = 17.0 г
        # Разом: 320.0 мл, 327.0 г
        res = calculate_paint_mix(
            mode="volume",
            target_amount="320",
            components=[
                {"role": "base", "product": self.clearcoat, "parts": 100},
                {"role": "hardener", "product": self.hardener, "parts": 50},
                {"role": "reducer", "product": self.reducer, "parts": 10},
            ],
        )
        self.assertEqual(res["total_ml"], "320.0")
        self.assertEqual(res["total_grams"], "327.0")
        self.assertEqual(res["rows"][0]["ml"], "200.0")
        self.assertEqual(res["rows"][0]["grams"], "200.0")
        self.assertEqual(res["rows"][0]["cumulative_grams"], "200.0")
        self.assertEqual(res["rows"][1]["grams"], "110.0")
        self.assertEqual(res["rows"][1]["cumulative_grams"], "310.0")
        self.assertEqual(res["rows"][2]["grams"], "17.0")
        self.assertEqual(res["rows"][2]["cumulative_grams"], "327.0")

    def test_weight_mode_uses_effective_density_and_conserves_total_mass(self):
        from invoce.paint_mixing import calculate_paint_mix

        # Пропорція 2:1:0 (w_base=2/3, w_hard=1/3), rho_base=1.0, rho_hard=1.1 -> rho_eff = 3.1/3
        # Ціль: 310 г -> V_total = 300 мл -> m_base = 200.0 г (200.0 мл), m_hard = 110.0 г (100.0 мл)
        res = calculate_paint_mix(
            mode="weight",
            target_amount="310",
            components=[
                {"role": "base", "product": self.clearcoat, "parts": 2},
                {"role": "hardener", "product": self.hardener, "parts": 1},
            ],
        )
        self.assertEqual(res["total_grams"], "310.0")
        self.assertEqual(res["total_ml"], "300.0")
        self.assertEqual(res["rows"][0]["grams"], "200.0")
        self.assertEqual(res["rows"][0]["ml"], "200.0")
        self.assertEqual(res["rows"][1]["grams"], "110.0")
        self.assertEqual(res["rows"][1]["ml"], "100.0")

    def test_from_base_mode_computes_added_components_and_cumulative_scale(self):
        from invoce.paint_mixing import calculate_paint_mix

        # Вже налито 200 г основи (200 мл при густині 1.0), пропорція 100:50:10
        # Потрібно додати 100 мл (110.0 г) затверджувача і 20 мл (17.0 г) розчинника
        res = calculate_paint_mix(
            mode="weight",
            target_amount="200",
            from_base=True,
            components=[
                {"role": "base", "product": self.clearcoat, "parts": 100},
                {"role": "hardener", "product": self.hardener, "parts": 50},
                {"role": "reducer", "product": self.reducer, "parts": 10},
            ],
        )
        self.assertTrue(res["from_base"])
        self.assertEqual(res["total_add_grams"], "127.0")
        self.assertEqual(res["total_add_ml"], "120.0")
        self.assertEqual(res["total_grams"], "327.0")
        self.assertTrue(res["rows"][0]["already_poured"])
        self.assertEqual(res["rows"][0]["add_grams"], "0.0")
        self.assertEqual(res["rows"][0]["cumulative_grams"], "200.0")
        self.assertEqual(res["rows"][1]["add_grams"], "110.0")
        self.assertEqual(res["rows"][1]["cumulative_grams"], "310.0")
        self.assertEqual(res["rows"][2]["add_grams"], "17.0")
        self.assertEqual(res["rows"][2]["cumulative_grams"], "327.0")

    def test_missing_or_zero_density_raises_validation_error(self):
        from invoce.paint_mixing import calculate_paint_mix

        self.assertIsNone(self.unset_product.density_g_cm3)
        with self.assertRaises(ValidationError) as ctx:
            calculate_paint_mix(
                mode="volume",
                target_amount="200",
                components=[
                    {"role": "base", "product": self.clearcoat, "parts": 100},
                    {"role": "additive", "product": self.unset_product, "parts": 10},
                ],
            )
        self.assertIn("T-70", str(ctx.exception))

    def test_paint_mixing_page_and_calculate_api(self):
        call_command("seed_baslac_mixing", stdout=StringIO())
        page_url = reverse("invoce:paint_mixing")
        api_url = reverse("invoce:api_paint_mix_calculate")

        # Неавторизований API-запит повертає 401
        self.assertEqual(self.client.post(api_url, data="{}", content_type="application/json").status_code, 401)

        self.client.force_login(self.user)
        page_resp = self.client.get(page_url)
        self.assertEqual(page_resp.status_code, 200)
        self.assertContains(page_resp, "Калькулятор ЛФМ")
        self.assertContains(page_resp, "Ваги від основи")
        self.assertContains(page_resp, "Налито основи (г)")
        self.assertContains(page_resp, "Копіювати")
        self.assertContains(page_resp, "Скинути")
        self.assertNotContains(page_resp, "густина не задана")
        self.assertNotContains(page_resp, "г/см³")

        # Спрощений режим від основи без густини (працює навіть із продуктами без заданої густини)
        direct_resp = self.client.post(
            api_url,
            data=json.dumps(
                {
                    "mode": "weight",
                    "from_base": True,
                    "use_density": False,
                    "target_amount": 200,
                    "components": [
                        {"role": "base", "product_id": self.clearcoat.pk, "parts": 100},
                        {"role": "hardener", "product_id": self.hardener.pk, "parts": 50},
                        {"role": "additive", "product_id": self.unset_product.pk, "parts": 10},
                    ],
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(direct_resp.status_code, 200)
        direct_res = direct_resp.json()["result"]
        self.assertEqual(direct_res["total_add_grams"], "120.0")
        self.assertEqual(direct_res["total_grams"], "320.0")
        self.assertEqual(direct_res["rows"][1]["add_grams"], "100.0")
        self.assertEqual(direct_res["rows"][1]["cumulative_grams"], "300.0")
        self.assertEqual(direct_res["rows"][2]["add_grams"], "20.0")
        self.assertEqual(direct_res["rows"][2]["cumulative_grams"], "320.0")
        self.assertIn("col-ml-header", page_resp.content.decode("utf-8"))
        self.assertContains(page_resp, "target-minus-btn")
        self.assertContains(page_resp, "target-plus-btn")
        self.assertContains(page_resp, "TARGET_STEP = 50")
        self.assertContains(page_resp, "ozzy-select-dropdown")
        self.assertNotContains(page_resp, "Додати поверх")
        self.assertNotContains(page_resp, "ozzy-totals-bar")
        self.assertNotContains(page_resp, "summary-total-sum")
        self.assertNotContains(page_resp, "На вагах")
        self.assertNotContains(page_resp, "Налито ${baseVal}")

        # Перевіряємо перерахунок пропорцій схеми на питому вагу для UI
        from directory.models import MixingScheme
        from invoce.paint_mixing import compute_weight_parts_for_scheme

        scheme = MixingScheme.objects.get(name__startswith="baslac 40-10 Лак HS")
        w_parts = compute_weight_parts_for_scheme(scheme)

        # Пропорційний розрахунок у мл для стовпця в режимі грамів (з питомою вагою схеми baslac)
        ml_col_resp = self.client.post(
            api_url,
            data=json.dumps(
                {
                    "mode": "weight",
                    "from_base": True,
                    "use_density": False,
                    "target_amount": 200,
                    "components": [
                        {"role": "base", "product_id": scheme.base_product_id, "parts": w_parts["base_parts"]},
                        {"role": "hardener", "product_id": scheme.hardener_id, "parts": w_parts["hardener_parts"]},
                        {"role": "reducer", "product_id": scheme.reducer_id, "parts": w_parts["reducer_parts"]},
                    ],
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(ml_col_resp.status_code, 200)
        ml_rows = ml_col_resp.json()["result"]["rows"]
        # 200 г / 0.990 = 202.0 мл; 106.6 г / 1.055 = 101.0 мл; 17.6 г / 0.870 = 20.2 мл
        self.assertEqual(ml_rows[0]["ml"], "202.0")
        self.assertEqual(ml_rows[1]["ml"], "101.0")
        self.assertEqual(ml_rows[2]["ml"], "20.2")

        # У режимі мілілітрів перевіряємо накопичувальний об'єм (cumulative_ml)
        vol_cum_resp = self.client.post(
            api_url,
            data=json.dumps(
                {
                    "mode": "volume",
                    "from_base": True,
                    "use_density": False,
                    "target_amount": 200,
                    "components": [
                        {"role": "base", "product_id": scheme.base_product_id, "parts": 100},
                        {"role": "hardener", "product_id": scheme.hardener_id, "parts": 50},
                        {"role": "reducer", "product_id": scheme.reducer_id, "parts": 10},
                    ],
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(vol_cum_resp.status_code, 200)
        vol_rows = vol_cum_resp.json()["result"]["rows"]
        self.assertEqual(vol_rows[0]["cumulative_ml"], "200.0")
        self.assertEqual(vol_rows[1]["cumulative_ml"], "300.0")
        self.assertEqual(vol_rows[2]["cumulative_ml"], "320.0")
        self.assertContains(page_resp, "row.cumulative_ml")
        # 40-10 (0.990): 100, 50-15 (1.055): 50*1.055/0.990 = 53.3, 60-20 (0.870): 10*0.870/0.990 = 8.8
        self.assertEqual(w_parts["base_parts"], "100")
        self.assertEqual(w_parts["hardener_parts"], "53.3")
        self.assertEqual(w_parts["reducer_parts"], "8.8")
        self.assertIn("weight_hardener_parts", page_resp.content.decode("utf-8"))

        ok_resp = self.client.post(
            api_url,
            data=json.dumps(
                {
                    "mode": "volume",
                    "from_base": False,
                    "target_amount": 320,
                    "components": [
                        {"role": "base", "product_id": self.clearcoat.pk, "parts": 100},
                        {"role": "hardener", "product_id": self.hardener.pk, "parts": 50},
                        {"role": "reducer", "product_id": self.reducer.pk, "parts": 10},
                    ],
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(ok_resp.status_code, 200)
        ok_data = ok_resp.json()
        self.assertEqual(ok_data["status"], "success")
        self.assertEqual(ok_data["result"]["total_grams"], "327.0")

        # Перевіряємо помилку при продукті без густини
        bad_resp = self.client.post(
            api_url,
            data=json.dumps(
                {
                    "mode": "weight",
                    "target_amount": 100,
                    "components": [
                        {"role": "base", "product_id": self.unset_product.pk, "parts": 100},
                    ],
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(bad_resp.status_code, 400)
        self.assertEqual(bad_resp.json()["status"], "error")
        self.assertIn("T-70", bad_resp.json()["error"])


class MaterialCalculatorTests(TestCase):
    def setUp(self):
        from storage.models import Brand as StorageBrand, Category as StorageCategory, Material

        self.user = User.objects.create_user(username="painter", password="secret123")
        self.car_class = CarClass.objects.create(name="C")
        self.client_obj = Client.objects.create(
            first_name="Ігор", last_name="Коваль", phone="+380673334455"
        )
        self.car = Car.objects.create(
            license_plate="AA5555EE",
            brand="Toyota",
            model="Corolla",
            car_class=self.car_class,
            owner=self.client_obj,
        )
        self.order = Order.objects.create(client=self.client_obj, car=self.car)

        self.loc_front = Location.objects.create(name="Передня")
        self.hood = BodyElement.objects.create(name="Капот")
        self.door = BodyElement.objects.create(name="Двері")

        self.cat_paint = OperationCategory.objects.create(name="Малярні роботи")
        self.cat_mech = OperationCategory.objects.create(name="Арматурні роботи")
        self.op_paint = Operation.objects.create(name="Фарбування", category=self.cat_paint)
        self.op_disassembly = Operation.objects.create(name="Зняття/Встановлення", category=self.cat_mech)

        self.job_hood_paint = OrderOperation.objects.create(
            order=self.order,
            operation=self.op_paint,
            body_element=self.hood,
            location=self.loc_front,
            price=4500,
        )
        self.job_door_mech = OrderOperation.objects.create(
            order=self.order,
            operation=self.op_disassembly,
            body_element=self.door,
            price=800,
        )

        self.st_cat = StorageCategory.objects.create(name="Лаки та грунти", slug="laky-ta-grunty")
        self.st_brand = StorageBrand.objects.create(name="Dynacoat")
        self.primer = Material.objects.create(
            name="Грунт 2K HS",
            article="DYN-PR-1",
            category=self.st_cat,
            brand=self.st_brand,
            quantity=Decimal("10.000"),
            price_per_unit=Decimal("1000.00"),
            unit="l",
        )
        self.clearcoat = Material.objects.create(
            name="Лак HS 6000",
            article="DYN-CL-1",
            category=self.st_cat,
            brand=self.st_brand,
            quantity=Decimal("8.000"),
            price_per_unit=Decimal("1500.00"),
            unit="l",
        )
        self.tape = Material.objects.create(
            name="Скотч малярний 38мм",
            article="3M-TAPE-38",
            category=self.st_cat,
            brand=self.st_brand,
            quantity=Decimal("20.000"),
            price_per_unit=Decimal("120.00"),
            unit="pcs",
        )

    def test_material_calculator_requires_auth(self):
        self.assertEqual(self.client.get(reverse("invoce:material_calculator")).status_code, 302)
        self.assertEqual(
            self.client.get(reverse("invoce:order_material_calculator", args=[self.order.pk])).status_code,
            302,
        )
        self.assertEqual(
            self.client.post(
                reverse("invoce:api_save_order_materials", args=[self.order.pk]),
                data="{}",
                content_type="application/json",
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.post(
                reverse("invoce:api_save_material_template"),
                data="{}",
                content_type="application/json",
            ).status_code,
            401,
        )

    def test_navigation_part_extraction_saving_historical_price_and_templates(self):
        from invoce.material_calculator import extract_order_part_slots
        from invoce.models import MaterialCalculationTemplate, OrderMaterial

        self.client.force_login(self.user)

        # Перевірка входів з меню (без наряду) та з картки наряду
        menu_resp = self.client.get(reverse("invoce:material_calculator"))
        self.assertEqual(menu_resp.status_code, 200)
        self.assertContains(menu_resp, "Калькулятор матеріалів")
        self.assertContains(menu_resp, "Блок А. Розрахунок по деталях")
        self.assertContains(menu_resp, "Блок Б. Загальний список матеріалів")

        detail_resp = self.client.get(reverse("invoce:invoce_detail", args=[self.order.pk]))
        self.assertEqual(detail_resp.status_code, 200)
        mat_calc_url = reverse("invoce:order_material_calculator", args=[self.order.pk])
        self.assertContains(detail_resp, mat_calc_url, count=1)
        self.assertContains(detail_resp, "Додати або редагувати матеріали")

        order_calc_resp = self.client.get(reverse("invoce:order_material_calculator", args=[self.order.pk]))
        self.assertEqual(order_calc_resp.status_code, 200)
        self.assertEqual(order_calc_resp.context["part_slots"][0]["part_label"], "Капот — Передня")
        self.assertContains(order_calc_resp, "order-part-slots-data")
        self.assertContains(order_calc_resp, "ozzy-matrix-table")
        self.assertContains(order_calc_resp, "add-block-a-to-b-btn")
        self.assertContains(order_calc_resp, "block-a-collapse")
        self.assertContains(order_calc_resp, "toggle-block-a-btn")
        self.assertContains(order_calc_resp, "block-b-list-container")
        self.assertNotContains(order_calc_resp, "block-b-parts-container")
        self.assertNotContains(order_calc_resp, "block-b-general-container")

        # Деталь з роботою фарбування має is_paint=True, арматурна — False
        slots = extract_order_part_slots(self.order)
        self.assertEqual(len(slots), 2)
        self.assertTrue(slots[0]["is_paint"])
        self.assertFalse(slots[1]["is_paint"])

        # Зберігаємо 2 матеріали на Капот (Блок А) і 1 витратник у Блок Б
        save_url = reverse("invoce:api_save_order_materials", args=[self.order.pk])
        payload = {
            "block_a": [
                {
                    "order_operation_id": self.job_hood_paint.pk,
                    "body_element_id": self.hood.pk,
                    "location_id": self.loc_front.pk,
                    "material_id": self.primer.pk,
                    "quantity": "0.5",
                },
                {
                    "order_operation_id": self.job_hood_paint.pk,
                    "body_element_id": self.hood.pk,
                    "location_id": self.loc_front.pk,
                    "material_id": self.clearcoat.pk,
                    "quantity": "0.4",
                },
            ],
            "block_b": [
                {
                    "material_id": self.tape.pk,
                    "quantity": "2",
                }
            ],
        }
        save_resp = self.client.post(save_url, data=json.dumps(payload), content_type="application/json")
        self.assertEqual(save_resp.status_code, 200)
        save_data = save_resp.json()
        # Блок А: 0.5*1000 + 0.4*1500 = 500 + 600 = 1100.00; Блок Б: 2*120 = 240.00; Разом: 1340.00
        self.assertEqual(save_data["block_a_total"], "1100.00")
        self.assertEqual(save_data["block_b_total"], "240.00")
        self.assertEqual(save_data["materials_total"], "1340.00")
        self.assertEqual(save_data["saved_count"], 3)

        self.order.refresh_from_db()
        self.assertEqual(self.order.materials_total, Decimal("1340.00"))
        self.assertEqual(OrderMaterial.objects.filter(order=self.order).count(), 3)

        # Залишки зі складу НЕ списуються автоматично
        self.primer.refresh_from_db()
        self.tape.refresh_from_db()
        self.assertEqual(self.primer.quantity, Decimal("10.000"))
        self.assertEqual(self.tape.quantity, Decimal("20.000"))

        # Історичні ціни в збереженому наряді не ламаються при зміні ціни на складі
        self.primer.price_per_unit = Decimal("1400.00")
        self.primer.save(update_fields=["price_per_unit"])
        saved_primer = OrderMaterial.objects.get(order=self.order, material=self.primer)
        self.assertEqual(saved_primer.unit_price, Decimal("1000.00"))
        self.assertEqual(saved_primer.line_total, Decimal("500.00"))

        # Наряд показує зафіксовані матеріали з 5 колонками та єдину кнопку "Додати або редагувати матеріали"
        detail_after = self.client.get(reverse("invoce:invoce_detail", args=[self.order.pk]))
        self.assertContains(detail_after, "Витратні матеріали")
        self.assertContains(detail_after, "toggle-jobs-card-btn")
        self.assertContains(detail_after, "order-jobs-collapse")
        self.assertContains(detail_after, "toggle-materials-card-btn")
        self.assertContains(detail_after, "order-materials-collapse")
        self.assertContains(detail_after, "ozzy-materials-table")
        self.assertContains(detail_after, "Категорія")
        self.assertContains(detail_after, "Назва матеріалу")
        self.assertContains(detail_after, "Кількість")
        self.assertContains(detail_after, "Ціна")
        self.assertContains(detail_after, self.st_cat.name)
        self.assertContains(detail_after, "Грунт 2K HS")
        self.assertContains(detail_after, "detail-edit-materials-btn")
        self.assertContains(detail_after, "Додати або редагувати матеріали")
        self.assertNotContains(detail_after, "detail-writeoff-btn")
        self.assertNotContains(detail_after, "Списати зі складу")
        self.assertNotContains(detail_after, "Очікує списання")
        self.assertContains(detail_after, reverse("invoce:order_material_calculator", args=[self.order.pk]), count=1)
        self.assertEqual(detail_after.context["materials_total"], Decimal("1340.00"))
        self.assertEqual(detail_after.context["total_sum"], Decimal("5300"))

        # Перехід у калькулятор підтягує збережені позиції та дозволяє коригувати кількість із збереженням історичної ціни
        reopen_calc = self.client.get(reverse("invoce:order_material_calculator", args=[self.order.pk]))
        self.assertContains(reopen_calc, "saved-materials-card")
        self.assertTrue(reopen_calc.context["has_saved_materials"])
        html_body = reopen_calc.content.decode()
        self.assertLess(html_body.index("bootstrap.bundle.min.js"), html_body.index("populateUnifiedList"))
        self.assertEqual(len(reopen_calc.context["saved_block_a"]), 2)
        self.assertEqual(len(reopen_calc.context["saved_block_b"]), 1)
        edit_payload = {
            "block_a": [
                {
                    "order_material_id": saved_primer.pk,
                    "order_operation_id": self.job_hood_paint.pk,
                    "body_element_id": self.hood.pk,
                    "location_id": self.loc_front.pk,
                    "material_id": self.primer.pk,
                    "quantity": "1.0",
                }
            ],
            "block_b": [],
        }
        edit_resp = self.client.post(save_url, data=json.dumps(edit_payload), content_type="application/json")
        self.assertEqual(edit_resp.status_code, 200)
        self.assertEqual(edit_resp.json()["materials_total"], "1000.00")

        # Видалення всіх чернеток залишає порожній список матеріалів із сумою 0.00
        clear_resp = self.client.post(save_url, data=json.dumps({"block_a": [], "block_b": []}), content_type="application/json")
        self.assertEqual(clear_resp.status_code, 200)
        self.assertEqual(clear_resp.json()["materials_total"], "0.00")
        self.assertEqual(OrderMaterial.objects.filter(order=self.order).count(), 0)

        # Відновлюємо початкові 3 позиції для подальшого тесту шаблону
        self.client.post(save_url, data=json.dumps(payload), content_type="application/json")

        # Збереження шаблону та застосування до нового наряду
        tpl_resp = self.client.post(
            reverse("invoce:api_save_material_template"),
            data=json.dumps({**payload, "name": "Базове фарбування капота"}),
            content_type="application/json",
        )
        self.assertEqual(tpl_resp.status_code, 200)
        tpl_id = tpl_resp.json()["template"]["id"]
        self.assertTrue(MaterialCalculationTemplate.objects.filter(pk=tpl_id).exists())

        new_order = Order.objects.create(client=self.client_obj, car=self.car)
        OrderOperation.objects.create(
            order=new_order,
            operation=self.op_paint,
            body_element=self.hood,
            location=self.loc_front,
            price=4500,
        )

        apply_url = reverse("invoce:api_apply_material_template", args=[tpl_id])
        apply_resp = self.client.get(apply_url, {"order_id": new_order.pk})
        self.assertEqual(apply_resp.status_code, 200)
        applied = apply_resp.json()
        self.assertEqual(len(applied["block_a"]), 2)
        self.assertEqual(len(applied["block_b"]), 1)
        # У новому наряді підтягується вже актуальна ціна зі складу (1400.00 * 0.5 = 700.00)
        self.assertEqual(applied["block_a"][0]["unit_price"], "1400.00")
        self.assertEqual(applied["block_a"][0]["line_total"], "700.00")
        self.assertEqual(applied["block_a"][0]["part_label"], "Капот — Передня")

    def test_recipe_expansion_and_separate_sku_write_off_in_calculator(self):
        from invoce.models import OrderMaterial
        from storage.models import Material, StorageMixingRecipe, StorageMixingRecipeComponent

        hardener = Material.objects.create(
            name="Затверджувач 2:1",
            article="DYN-HRD-1",
            category=self.st_cat,
            brand=self.st_brand,
            quantity=Decimal("5.000"),
            price_per_unit=Decimal("1800.00"),
            unit="l",
        )
        reducer = Material.objects.create(
            name="Розчинник акриловий",
            article="DYN-RED-1",
            category=self.st_cat,
            brand=self.st_brand,
            quantity=Decimal("6.000"),
            price_per_unit=Decimal("600.00"),
            unit="l",
        )
        recipe = StorageMixingRecipe.objects.create(
            base_material=self.clearcoat,
            name="Лак 2:1 + 10%",
            ratio_unit="volume",
            is_default=True,
        )
        StorageMixingRecipeComponent.objects.create(
            recipe=recipe, role="hardener", material=hardener, ratio=Decimal("0.500"), sort_order=1
        )
        StorageMixingRecipeComponent.objects.create(
            recipe=recipe, role="reducer", material=reducer, ratio=Decimal("0.100"), sort_order=2
        )

        # Auth check for write-off endpoint
        writeoff_url = reverse("invoce:api_write_off_order_materials", args=[self.order.pk])
        self.assertEqual(self.client.post(writeoff_url).status_code, 401)

        self.client.force_login(self.user)

        # Калькулятор передає рецепти у JSON контексті сторінки (без UI списання зі складу)
        calc_resp = self.client.get(reverse("invoce:order_material_calculator", args=[self.order.pk]))
        self.assertEqual(calc_resp.status_code, 200)
        self.assertContains(calc_resp, "recipes-by-material-data")
        self.assertNotContains(calc_resp, "write-off-order-btn")
        self.assertNotContains(calc_resp, "Списати зі складу")
        recipes_ctx = calc_resp.context["recipes_by_material"]
        self.assertIn(str(self.clearcoat.pk), recipes_ctx)
        self.assertEqual(recipes_ctx[str(self.clearcoat.pk)][0]["name"], "Лак 2:1 + 10%")
        # Фільтри складу в Блоці Б (категорії, бренди, залишки, пошук, сортування)
        self.assertIn("categories", calc_resp.context)
        self.assertIn("brands", calc_resp.context)
        self.assertIn("category_descendants", calc_resp.context)
        for dom_id in (
            "block-b-cat-chips",
            "block-b-filter-search",
            "block-b-filter-category",
            "block-b-filter-brand",
            "block-b-filter-stock",
            "block-b-filter-sort",
            "block-b-reset-filters-btn",
        ):
            self.assertContains(calc_resp, dom_id)

        # API розгортання рецепту: 0.400 л лаку -> 0.200 затверджувача + 0.040 розчинника
        expand_resp = self.client.get(
            reverse("invoce:api_expand_material_recipe"),
            {"material_id": self.clearcoat.pk, "quantity": "0.400"},
        )
        self.assertEqual(expand_resp.status_code, 200)
        exp_data = expand_resp.json()
        self.assertEqual(exp_data["kit_total"], "984.00")  # 600 + 360 + 24

        # Зберігаємо чернетку окремих SKU у наряд (залишки ще НЕ змінюються)
        payload = {
            "block_a": [
                {
                    "order_operation_id": self.job_hood_paint.pk,
                    "body_element_id": self.hood.pk,
                    "location_id": self.loc_front.pk,
                    "material_id": self.clearcoat.pk,
                    "quantity": "0.400",
                }
            ],
            "block_b": [
                {"material_id": hardener.pk, "quantity": "0.200"},
                {"material_id": reducer.pk, "quantity": "0.040"},
            ],
        }
        save_resp = self.client.post(
            reverse("invoce:api_save_order_materials", args=[self.order.pk]),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(save_resp.status_code, 200)
        self.clearcoat.refresh_from_db()
        hardener.refresh_from_db()
        reducer.refresh_from_db()
        self.assertEqual(self.clearcoat.quantity, Decimal("8.000"))
        self.assertEqual(hardener.quantity, Decimal("5.000"))
        self.assertEqual(reducer.quantity, Decimal("6.000"))

        # Явне списання зі складу зменшує окремі SKU і ставить written_off=True
        wo_resp = self.client.post(writeoff_url)
        self.assertEqual(wo_resp.status_code, 200)
        wo_data = wo_resp.json()
        self.assertEqual(wo_data["written_off_count"], 3)

        self.clearcoat.refresh_from_db()
        hardener.refresh_from_db()
        reducer.refresh_from_db()
        self.assertEqual(self.clearcoat.quantity, Decimal("7.600"))
        self.assertEqual(hardener.quantity, Decimal("4.800"))
        self.assertEqual(reducer.quantity, Decimal("5.960"))
        self.assertEqual(OrderMaterial.objects.filter(order=self.order, written_off=True).count(), 3)

        # Повторне списання нічого не дублює
        wo_again = self.client.post(writeoff_url)
        self.assertEqual(wo_again.status_code, 400)
        self.clearcoat.refresh_from_db()
        self.assertEqual(self.clearcoat.quantity, Decimal("7.600"))

        # Наступне збереження в режимі довідника вільно оновлює список матеріалів (навіть якщо раніше було списання)
        save_more = self.client.post(
            reverse("invoce:api_save_order_materials", args=[self.order.pk]),
            data=json.dumps({"block_a": [], "block_b": [{"material_id": self.tape.pk, "quantity": "1"}]}),
            content_type="application/json",
        )
        self.assertEqual(save_more.status_code, 200)
        self.assertEqual(OrderMaterial.objects.filter(order=self.order).count(), 1)
        self.order.refresh_from_db()
        self.assertEqual(self.order.materials_total, Decimal("120.00"))
