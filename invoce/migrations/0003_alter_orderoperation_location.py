import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("directory", "0004_remove_bodyelement_location_and_unique_name"),
        ("invoce", "0002_orderoperation"),
    ]

    operations = [
        migrations.AlterField(
            model_name="orderoperation",
            name="location",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                to="directory.location",
                verbose_name="Локація",
            ),
        ),
    ]
