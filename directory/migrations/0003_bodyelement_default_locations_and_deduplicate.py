from collections import defaultdict
from django.db import migrations, models


def migrate_locations_and_merge_duplicates(apps, schema_editor):
    BodyElement = apps.get_model("directory", "BodyElement")
    connection = schema_editor.connection
    existing_tables = set(connection.introspection.table_names())

    grouped = defaultdict(list)
    for element in BodyElement.objects.order_by("id"):
        grouped[element.name].append(element)

    for _name, elements in grouped.items():
        canonical = elements[0]
        for element in elements:
            if element.location_id:
                canonical.default_locations.add(element.location_id)

        if len(elements) == 1:
            continue

        dup_ids = [el.pk for el in elements[1:]]
        with connection.cursor() as cursor:
            if "invoce_orderoperation" in existing_tables:
                placeholders = ", ".join(["%s"] * len(dup_ids))
                cursor.execute(
                    f"UPDATE invoce_orderoperation SET body_element_id = %s WHERE body_element_id IN ({placeholders})",
                    [canonical.pk, *dup_ids],
                )

            if "workshop_servicejob" in existing_tables:
                placeholders = ", ".join(["%s"] * len(dup_ids))
                cursor.execute(
                    f"UPDATE workshop_servicejob SET element_item_id = %s WHERE element_item_id IN ({placeholders})",
                    [canonical.pk, *dup_ids],
                )

            if "finance_matrixprice" in existing_tables:
                for dup_id in dup_ids:
                    cursor.execute(
                        "SELECT id, car_class_id, operation_id, operation_modifier_id "
                        "FROM finance_matrixprice WHERE element_item_id = %s",
                        [dup_id],
                    )
                    for mp_id, cc_id, op_id, mod_id in cursor.fetchall():
                        if mod_id is None:
                            cursor.execute(
                                "SELECT id FROM finance_matrixprice "
                                "WHERE car_class_id = %s AND element_item_id = %s "
                                "AND operation_id = %s AND operation_modifier_id IS NULL",
                                [cc_id, canonical.pk, op_id],
                            )
                        else:
                            cursor.execute(
                                "SELECT id FROM finance_matrixprice "
                                "WHERE car_class_id = %s AND element_item_id = %s "
                                "AND operation_id = %s AND operation_modifier_id = %s",
                                [cc_id, canonical.pk, op_id, mod_id],
                            )
                        if cursor.fetchone():
                            cursor.execute(
                                "DELETE FROM finance_matrixprice WHERE id = %s",
                                [mp_id],
                            )
                        else:
                            cursor.execute(
                                "UPDATE finance_matrixprice SET element_item_id = %s WHERE id = %s",
                                [canonical.pk, mp_id],
                            )

        BodyElement.objects.filter(pk__in=dup_ids).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("directory", "0002_remove_operationmodifier_operation_and_more"),
    ]

    operations = [
        migrations.AlterUniqueTogether(
            name="bodyelement",
            unique_together=set(),
        ),
        migrations.AddField(
            model_name="bodyelement",
            name="default_locations",
            field=models.ManyToManyField(
                blank=True,
                related_name="body_elements",
                to="directory.location",
                verbose_name="Допустимі локації",
            ),
        ),
        migrations.RunPython(
            migrate_locations_and_merge_duplicates,
            migrations.RunPython.noop,
        ),
    ]
