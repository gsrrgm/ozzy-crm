import json

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from directory.models import (
    BodyElement,
    CarClass,
    Location,
    Operation,
    OperationCategory,
    OperationModifier,
)
from invoce.models import Car, Client, Order, OrderOperation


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
        self.mod_triple.operation.add(self.operation)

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
