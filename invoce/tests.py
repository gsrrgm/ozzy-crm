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
        self.location = Location.objects.create(name="Передня частина")
        self.part = BodyElement.objects.create(name="Капот", location=self.location)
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

    def test_authenticated_user_can_save_and_deduplicate_without_modifier(self):
        self.client.force_login(self.user)
        url = reverse("invoce:api_add_works", args=[self.order.pk])

        # 1. Додаємо Капот + Фарбування (Стандарт)
        resp1 = self.client.post(
            url,
            data=json.dumps(
                {
                    "items": [
                        {
                            "part_id": self.part.pk,
                            "operation_id": self.operation.pk,
                            "modifier_id": None,
                        }
                    ],
                    "sync": True,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(resp1.status_code, 200)
        self.assertEqual(OrderOperation.objects.filter(order=self.order).count(), 1)

        # 2. Перезаписуємо модифікатор на Тришарове — дублікат не створюється
        resp2 = self.client.post(
            url,
            data=json.dumps(
                {
                    "items": [
                        {
                            "part_id": self.part.pk,
                            "operation_id": self.operation.pk,
                            "modifier_id": self.mod_triple.pk,
                        }
                    ],
                    "sync": True,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(resp2.status_code, 200)
        jobs = OrderOperation.objects.filter(order=self.order)
        self.assertEqual(jobs.count(), 1)
        self.assertEqual(jobs.first().modifier, self.mod_triple)
