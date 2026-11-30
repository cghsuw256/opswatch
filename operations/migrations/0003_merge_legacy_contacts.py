from django.db import migrations


def merge_legacy_contacts(apps, schema_editor):
    employees = apps.get_model("inventory", "Employee").objects.using(schema_editor.connection.alias)
    for local_part in ("seoyeon.kim", "minjun.lee", "doyun.park", "harin.choi"):
        legacy = employees.filter(email=f"{local_part}@opswatch.lab")
        email = f"{local_part}@example.invalid"
        if employees.filter(email=email).exists():
            legacy.delete()
        else:
            legacy.update(email=email)


class Migration(migrations.Migration):
    dependencies = [("inventory", "0002_server_diagnostics_permission")]
    operations = [migrations.RunPython(merge_legacy_contacts)]
