from django.db import migrations, models


def copy_category_element_links(apps, schema_editor):
    OperationCategory = apps.get_model("directory", "OperationCategory")
    BodyElement = apps.get_model("directory", "BodyElement")

    OldThrough = OperationCategory.body_elements.through
    NewThrough = BodyElement.categories.through

    old_links = list(
        OldThrough.objects.values_list("operationcategory_id", "bodyelement_id")
    )
    if not old_links:
        return

    NewThrough.objects.bulk_create(
        [
            NewThrough(bodyelement_id=part_id, operationcategory_id=cat_id)
            for cat_id, part_id in old_links
        ],
        ignore_conflicts=True,
    )


class Migration(migrations.Migration):

    dependencies = [
        ("directory", "0007_operationcategory_body_elements"),
    ]

    operations = [
        migrations.AddField(
            model_name="bodyelement",
            name="categories",
            field=models.ManyToManyField(
                blank=True,
                related_name="temp_body_elements",
                to="directory.operationcategory",
                verbose_name="Категорії робіт",
            ),
        ),
        migrations.RunPython(
            copy_category_element_links,
            migrations.RunPython.noop,
        ),
        migrations.RemoveField(
            model_name="operationcategory",
            name="body_elements",
        ),
        migrations.AlterField(
            model_name="bodyelement",
            name="categories",
            field=models.ManyToManyField(
                blank=True,
                related_name="body_elements",
                to="directory.operationcategory",
                verbose_name="Категорії робіт",
            ),
        ),
    ]
