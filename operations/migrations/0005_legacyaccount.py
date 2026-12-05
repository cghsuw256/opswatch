from django.conf import settings
from django.contrib.auth.hashers import check_password
from django.db import migrations, models
import django.db.models.deletion


def populate_legacy_credentials(apps, schema_editor):
    User = apps.get_model(settings.AUTH_USER_MODEL)
    LegacyAccount = apps.get_model("inventory", "LegacyAccount")
    alias = schema_editor.connection.alias
    for user in User.objects.using(alias).filter(username__in=["maint", "harin", "minjun", "seoyeon"]):
        if user.username == "maint":
            password = "maint123"
        else:
            password = next((candidate for candidate in ("opswatch123456", "LabAccess!2026")
                             if check_password(candidate, user.password)), None)
        if password is not None:
            LegacyAccount.objects.using(alias).get_or_create(user_id=user.pk, defaults={"password": password})


class Migration(migrations.Migration):
    dependencies = [
        ("inventory", "0004_patchedaccount"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name="LegacyAccount",
            fields=[
                ("user", models.OneToOneField(
                    on_delete=django.db.models.deletion.CASCADE,
                    primary_key=True, related_name="legacy_account",
                    serialize=False, to=settings.AUTH_USER_MODEL,
                )),
                ("password", models.CharField(max_length=200)),
            ],
        ),
        migrations.RunPython(populate_legacy_credentials, migrations.RunPython.noop),
    ]
