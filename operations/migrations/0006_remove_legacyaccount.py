from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_legacy_password"),
        ("inventory", "0005_legacyaccount"),
    ]
    operations = [migrations.DeleteModel(name="LegacyAccount")]
