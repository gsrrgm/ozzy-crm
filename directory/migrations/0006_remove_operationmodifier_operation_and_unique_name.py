from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("directory", "0005_operation_default_modifiers_and_deduplicate"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="operationmodifier",
            name="operation",
        ),
        migrations.AlterField(
            model_name="operationmodifier",
            name="name",
            field=models.CharField(
                max_length=50, unique=True, verbose_name="Назва модифікатора"
            ),
        ),
        migrations.AlterModelOptions(
            name="operationmodifier",
            options={
                "ordering": ["name"],
                "verbose_name": "Модифікатор",
                "verbose_name_plural": "6. Модифікатори",
            },
        ),
    ]
