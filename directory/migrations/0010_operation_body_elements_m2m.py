from django.db import migrations, models


def seed_operation_body_elements_from_categories(apps, schema_editor):
    """Переносить існуючі зв'язки деталей із категорій у відповідні операції."""
    Operation = apps.get_model("directory", "Operation")
    BodyElement = apps.get_model("directory", "BodyElement")

    CategoryElementThrough = BodyElement.categories.through
    cat_to_parts = {}
    for cat_id, part_id in CategoryElementThrough.objects.values_list("operationcategory_id", "bodyelement_id"):
        cat_to_parts.setdefault(cat_id, []).append(part_id)

    if not cat_to_parts:
        return

    OpElementThrough = Operation.body_elements.through
    links = []
    for op_id, cat_id in Operation.objects.values_list("id", "category_id"):
        for part_id in cat_to_parts.get(cat_id, ()):
            links.append(OpElementThrough(operation_id=op_id, bodyelement_id=part_id))

    if links:
        OpElementThrough.objects.bulk_create(links, ignore_conflicts=True)


class Migration(migrations.Migration):

    dependencies = [
        ("directory", "0009_paintproduct_mixingscheme"),
    ]

    operations = [
        migrations.AddField(
            model_name="operation",
            name="body_elements",
            field=models.ManyToManyField(
                blank=True,
                related_name="operations",
                to="directory.bodyelement",
                verbose_name="Доступні деталі",
            ),
        ),
        migrations.RunPython(
            seed_operation_body_elements_from_categories,
            migrations.RunPython.noop,
        ),
    ]
