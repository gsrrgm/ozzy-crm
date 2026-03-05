from django.test import TestCase
from workshop.models import Operation, OperationCategory, CarClass, MatrixPrice, Order, Car
from workshop.services import price_services, job_services

# workshop/tests/test_services.py
from django.test import TestCase
from workshop.models import (
    Operation, OperationCategory, CarClass, 
    MatrixPrice, BodyElement, Order, Car
)

# workshop/tests/test_services.py
from django.test import TestCase
from workshop.models import (
    Operation, OperationCategory, CarClass, 
    MatrixPrice, BodyElement, OperationModifier, # Додали модель модифікатора
    Order, Car
)

# workshop/tests/test_services.py

class PriceServiceTest(TestCase):
    def setUp(self):
        # 1. Створюємо базові довідники
        self.category = OperationCategory.objects.create(name="Малярка")
        self.car_class = CarClass.objects.create(name="Седан")
        self.element = BodyElement.objects.create(name="Передній бампер")
        
        # 2. Створюємо операцію
        self.operation = Operation.objects.create(
            name="Фарбування", 
            category=self.category
        )
        
        # 3. Створюємо модифікатор (прив'язаний до операції)
        self.modifier = OperationModifier.objects.create(
            name="Стандарт",
            operation=self.operation
        )
        
        # 4. Створюємо запис у матриці цін (MatrixPrice)
        # Тепер усі поля збігаються з твоєю моделлю
        self.matrix_entry = MatrixPrice.objects.create(
            car_class=self.car_class,
            element_item=self.element,
            operation=self.operation,
            operation_modifier=self.modifier,
            price=1000.00
        )

    def test_price_is_found_correctly(self):
        """Перевіряємо, чи наш сервіс знаходить ціну за всіма параметрами"""
        from workshop.services.price_services import get_operation_price
        
        price = get_operation_price(
            operation=self.operation,
            car_class=self.car_class,
            element_item=self.element,
            operation_modifier=self.modifier
        )
        self.assertEqual(price, 1000.00)

    def test_get_operation_price_returns_correct_value(self):
        """Перевіряємо, чи сервіс знаходить правильну ціну"""
        price = price_services.get_operation_price(
        self.operation, 
        self.car_class, 
        self.element, 
        self.modifier
    )
        self.assertEqual(price, 1000)

    def test_get_operation_price_returns_zero_if_not_found(self):
        other_class = CarClass.objects.create(name="Вантажівка")
        price = price_services.get_operation_price(
            self.operation, 
            other_class, 
            self.element,  # Додаємо
            self.modifier  # Додаємо
        )
        self.assertEqual(price, 0)

    def test_create_bulk_service_jobs(self):
        # Створюємо машину та наряд
        car = Car.objects.create(car_class=self.car_class, license_plate="AA1111AA")
        order = Order.objects.create(car=car)
        
        # Список робіт для додавання (у нас одна)
        operations = [self.operation]
        
        # Викликаємо сервіс
        job_services.create_bulk_service_jobs(
            order=order,
            operations=operations,
            element_item=self.element, 
            modifier=self.modifier
        )
        
        # Перевіряємо результат
        from workshop.models import ServiceJob
        self.assertEqual(ServiceJob.objects.count(), 1)
        
        job = ServiceJob.objects.first()
        self.assertEqual(job.price, 1000) # Перевіряємо, що сервіс цін спрацював усередині
        self.assertEqual(job.category, self.category) # Перевіряємо авто-категорію