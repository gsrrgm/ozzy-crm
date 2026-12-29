from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("invoce", "0009_order_materials_and_templates"),
    ]

    operations = [
        migrations.AddField(
            model_name="ordermaterial",
            name="written_off",
            field=models.BooleanField(default=False, verbose_name="Списано зі складу"),
        ),
    ]
