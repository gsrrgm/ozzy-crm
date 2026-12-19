from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("directory", "0003_bodyelement_default_locations_and_deduplicate"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="bodyelement",
            name="location",
        ),
        migrations.AlterField(
            model_name="bodyelement",
            name="name",
            field=models.CharField(
                max_length=100, unique=True, verbose_name="Назва деталі"
            ),
        ),
        migrations.AlterModelOptions(
            name="bodyelement",
            options={
                "ordering": ["name"],
                "verbose_name": "Деталь кузова",
                "verbose_name_plural": "3. Каталог деталей",
            },
        ),
    ]
