from decimal import Decimal

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("directory", "0010_operation_body_elements_m2m"),
        ("invoce", "0008_alter_car_license_plate"),
        ("storage", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="order",
            name="materials_total",
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal("0.00"),
                max_digits=12,
                verbose_name="Сума матеріалів (грн)",
            ),
        ),
        migrations.CreateModel(
            name="MaterialCalculationTemplate",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "name",
                    models.CharField(
                        max_length=120, unique=True, verbose_name="Назва шаблону"
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "created_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="material_templates",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="Створив",
                    ),
                ),
            ],
            options={
                "verbose_name": "Шаблон калькулятора матеріалів",
                "verbose_name_plural": "Шаблони калькулятора матеріалів",
                "ordering": ["name"],
            },
        ),
        migrations.CreateModel(
            name="MaterialTemplateItem",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "block_type",
                    models.CharField(
                        choices=[
                            ("part", "Блок А — по деталях"),
                            ("general", "Блок Б — загальні матеріали"),
                        ],
                        default="part",
                        max_length=16,
                        verbose_name="Блок",
                    ),
                ),
                (
                    "quantity",
                    models.DecimalField(
                        decimal_places=3,
                        default=Decimal("0.000"),
                        max_digits=10,
                        verbose_name="Кількість",
                    ),
                ),
                ("sort_order", models.PositiveIntegerField(default=0, verbose_name="Порядок")),
                (
                    "body_element",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        to="directory.bodyelement",
                        verbose_name="Деталь кузова",
                    ),
                ),
                (
                    "location",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        to="directory.location",
                        verbose_name="Локація",
                    ),
                ),
                (
                    "material",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="template_items",
                        to="storage.material",
                        verbose_name="Матеріал",
                    ),
                ),
                (
                    "template",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="items",
                        to="invoce.materialcalculationtemplate",
                        verbose_name="Шаблон",
                    ),
                ),
            ],
            options={
                "verbose_name": "Позиція шаблону матеріалів",
                "verbose_name_plural": "Позиції шаблонів матеріалів",
                "ordering": ["block_type", "sort_order", "id"],
            },
        ),
        migrations.CreateModel(
            name="OrderMaterial",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "block_type",
                    models.CharField(
                        choices=[
                            ("part", "Блок А — по деталях"),
                            ("general", "Блок Б — загальні матеріали"),
                        ],
                        default="part",
                        max_length=16,
                        verbose_name="Блок",
                    ),
                ),
                (
                    "part_label",
                    models.CharField(
                        blank=True, max_length=160, verbose_name="Назва деталі"
                    ),
                ),
                (
                    "material_name",
                    models.CharField(max_length=255, verbose_name="Назва матеріалу"),
                ),
                (
                    "unit",
                    models.CharField(
                        choices=[
                            ("pcs", "шт"),
                            ("l", "л"),
                            ("ml", "мл"),
                            ("kg", "кг"),
                            ("g", "г"),
                            ("m", "м"),
                        ],
                        default="pcs",
                        max_length=10,
                        verbose_name="Од. вим.",
                    ),
                ),
                (
                    "quantity",
                    models.DecimalField(
                        decimal_places=3,
                        default=Decimal("0.000"),
                        max_digits=10,
                        verbose_name="Кількість",
                    ),
                ),
                (
                    "unit_price",
                    models.DecimalField(
                        decimal_places=2,
                        default=Decimal("0.00"),
                        max_digits=10,
                        verbose_name="Ціна за од. (грн)",
                    ),
                ),
                (
                    "line_total",
                    models.DecimalField(
                        decimal_places=2,
                        default=Decimal("0.00"),
                        max_digits=12,
                        verbose_name="Сума (грн)",
                    ),
                ),
                ("sort_order", models.PositiveIntegerField(default=0, verbose_name="Порядок")),
                (
                    "body_element",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        to="directory.bodyelement",
                        verbose_name="Деталь кузова",
                    ),
                ),
                (
                    "location",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        to="directory.location",
                        verbose_name="Локація",
                    ),
                ),
                (
                    "material",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="order_usages",
                        to="storage.material",
                        verbose_name="Матеріал зі складу",
                    ),
                ),
                (
                    "order",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="used_materials",
                        to="invoce.order",
                        verbose_name="Наряд-замовлення",
                    ),
                ),
                (
                    "order_operation",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="material_usages",
                        to="invoce.orderoperation",
                        verbose_name="Позиція наряду",
                    ),
                ),
            ],
            options={
                "verbose_name": "Матеріал у наряді",
                "verbose_name_plural": "Матеріали по наряду",
                "ordering": ["block_type", "sort_order", "id"],
            },
        ),
    ]
