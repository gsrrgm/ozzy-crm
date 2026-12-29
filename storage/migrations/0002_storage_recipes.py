from decimal import Decimal

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("storage", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="StorageMixingRecipe",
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
                    models.CharField(max_length=150, verbose_name="Назва схеми / рецепта"),
                ),
                (
                    "ratio_unit",
                    models.CharField(
                        choices=[
                            ("volume", "За об'ємом (мл / л)"),
                            ("weight", "За вагою (г / кг)"),
                        ],
                        default="volume",
                        max_length=10,
                        verbose_name="Одиниця пропорції",
                    ),
                ),
                (
                    "is_default",
                    models.BooleanField(
                        default=False, verbose_name="Активний за замовчуванням"
                    ),
                ),
                ("is_active", models.BooleanField(default=True, verbose_name="Активний")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "base_material",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="mixing_recipes",
                        to="storage.material",
                        verbose_name="Базовий матеріал",
                    ),
                ),
            ],
            options={
                "verbose_name": "Рецепт змішування (склад)",
                "verbose_name_plural": "Рецепти змішування (склад)",
                "ordering": ["base_material__name", "-is_default", "name"],
                "unique_together": {("base_material", "name")},
            },
        ),
        migrations.CreateModel(
            name="StorageMixingRecipeComponent",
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
                    "role",
                    models.CharField(
                        choices=[
                            ("base", "База / Основа"),
                            ("hardener", "Затверджувач"),
                            ("reducer", "Розчинник"),
                            ("additive", "Добавка"),
                        ],
                        default="hardener",
                        max_length=16,
                        verbose_name="Роль компонента",
                    ),
                ),
                (
                    "ratio",
                    models.DecimalField(
                        decimal_places=3,
                        default=Decimal("1.000"),
                        help_text="Відносна частка або коефіцієнт (напр., 100 : 50 : 10 або 0.500 до 1 бази).",
                        max_digits=10,
                        verbose_name="Коефіцієнт / Частка",
                    ),
                ),
                ("sort_order", models.PositiveIntegerField(default=0, verbose_name="Порядок")),
                (
                    "material",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="recipe_components",
                        to="storage.material",
                        verbose_name="Матеріал складу",
                    ),
                ),
                (
                    "recipe",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="components",
                        to="storage.storagemixingrecipe",
                        verbose_name="Рецепт",
                    ),
                ),
            ],
            options={
                "verbose_name": "Компонент рецепта",
                "verbose_name_plural": "Компоненти рецептів",
                "ordering": ["sort_order", "id"],
            },
        ),
    ]
