from collections import defaultdict

from django.db import migrations, models


def migrate_modifiers_and_merge_duplicates(apps, schema_editor):
    Operation = apps.get_model("directory", "Operation")
    OperationModifier = apps.get_model("directory", "OperationModifier")
    connection = schema_editor.connection
    existing_tables = set(connection.introspection.table_names())

    old_links = []
    if "directory_operationmodifier_operation" in existing_tables:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT operation_id, operationmodifier_id "
                "FROM directory_operationmodifier_operation"
            )
            old_links = cursor.fetchall()

    grouped = defaultdict(list)
    for mod in OperationModifier.objects.order_by("id"):
        grouped[mod.name.strip()].append(mod)

    id_to_canonical = {}
    for clean_name, mods in grouped.items():
        canonical = mods[0]
        if canonical.name != clean_name:
            canonical.name = clean_name
            canonical.save(update_fields=["name"])
        for mod in mods:
            id_to_canonical[mod.pk] = canonical.pk

    if "Стандарт" in grouped:
        standard_mod = grouped["Стандарт"][0]
    else:
        standard_mod = OperationModifier.objects.create(name="Стандарт")

    # Переносимо існуючі зв'язки в Operation.default_modifiers та додаємо «Стандарт» (без дублікатів)
    ThroughModel = Operation.default_modifiers.through
    ops_by_id = {op.pk: op for op in Operation.objects.all()}
    unique_pairs = set()
    for op_id, old_mod_id in old_links:
        canon_id = id_to_canonical.get(old_mod_id)
        if op_id in ops_by_id and canon_id:
            unique_pairs.add((op_id, canon_id))

    for op_id in ops_by_id:
        unique_pairs.add((op_id, standard_mod.pk))

    if unique_pairs:
        ThroughModel.objects.bulk_create(
            [
                ThroughModel(operation_id=op_id, operationmodifier_id=mod_id)
                for op_id, mod_id in sorted(unique_pairs)
            ],
            ignore_conflicts=True,
        )

    # Об'єднуємо посилання для дублікатів модифікаторів
    for _name, mods in grouped.items():
        if len(mods) <= 1:
            continue

        canonical = mods[0]
        dup_ids = [m.pk for m in mods[1:]]
        placeholders = ", ".join(["%s"] * len(dup_ids))

        with connection.cursor() as cursor:
            if "invoce_orderoperation" in existing_tables:
                cursor.execute(
                    f"UPDATE invoce_orderoperation SET modifier_id = %s WHERE modifier_id IN ({placeholders})",
                    [canonical.pk, *dup_ids],
                )

            if "workshop_servicejob" in existing_tables:
                cursor.execute(
                    f"UPDATE workshop_servicejob SET operation_modifier_id = %s "
                    f"WHERE operation_modifier_id IN ({placeholders})",
                    [canonical.pk, *dup_ids],
                )

            if "finance_matrixprice" in existing_tables:
                for dup_id in dup_ids:
                    cursor.execute(
                        "SELECT id, car_class_id, element_item_id, operation_id "
                        "FROM finance_matrixprice WHERE operation_modifier_id = %s",
                        [dup_id],
                    )
                    for mp_id, cc_id, el_id, op_id in cursor.fetchall():
                        cursor.execute(
                            "SELECT id FROM finance_matrixprice "
                            "WHERE car_class_id = %s AND element_item_id = %s "
                            "AND operation_id = %s AND operation_modifier_id = %s",
                            [cc_id, el_id, op_id, canonical.pk],
                        )
                        if cursor.fetchone():
                            cursor.execute(
                                "DELETE FROM finance_matrixprice WHERE id = %s",
                                [mp_id],
                            )
                        else:
                            cursor.execute(
                                "UPDATE finance_matrixprice SET operation_modifier_id = %s WHERE id = %s",
                                [canonical.pk, mp_id],
                            )

        OperationModifier.objects.filter(pk__in=dup_ids).delete()

    # Проставляємо «Стандарт» за замовчуванням там, де модифікатор був NULL
    with connection.cursor() as cursor:
        if "invoce_orderoperation" in existing_tables:
            cursor.execute(
                "UPDATE invoce_orderoperation SET modifier_id = %s WHERE modifier_id IS NULL",
                [standard_mod.pk],
            )

        if "finance_matrixprice" in existing_tables:
            cursor.execute(
                "SELECT id, car_class_id, element_item_id, operation_id "
                "FROM finance_matrixprice WHERE operation_modifier_id IS NULL"
            )
            for mp_id, cc_id, el_id, op_id in cursor.fetchall():
                cursor.execute(
                    "SELECT id FROM finance_matrixprice "
                    "WHERE car_class_id = %s AND element_item_id = %s "
                    "AND operation_id = %s AND operation_modifier_id = %s",
                    [cc_id, el_id, op_id, standard_mod.pk],
                )
                if cursor.fetchone():
                    cursor.execute(
                        "DELETE FROM finance_matrixprice WHERE id = %s",
                        [mp_id],
                    )
                else:
                    cursor.execute(
                        "UPDATE finance_matrixprice SET operation_modifier_id = %s WHERE id = %s",
                        [standard_mod.pk, mp_id],
                    )


class Migration(migrations.Migration):

    dependencies = [
        ("directory", "0004_remove_bodyelement_location_and_unique_name"),
    ]

    operations = [
        migrations.AddField(
            model_name="operation",
            name="default_modifiers",
            field=models.ManyToManyField(
                blank=True,
                related_name="operations",
                to="directory.operationmodifier",
                verbose_name="Допустимі модифікатори",
            ),
        ),
        migrations.RunPython(
            migrate_modifiers_and_merge_duplicates,
            migrations.RunPython.noop,
        ),
    ]
