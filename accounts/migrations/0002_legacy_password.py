from django.db import migrations, models
from django.db.models import OuterRef, Subquery


def move_passwords(apps, schema_editor):
    alias = schema_editor.connection.alias
    User = apps.get_model("accounts", "User")
    LegacyAccount = apps.get_model("inventory", "LegacyAccount")
    passwords = LegacyAccount.objects.using(alias).filter(user_id=OuterRef("pk"))
    User.objects.using(alias).update(legacy_password=Subquery(passwords.values("password")[:1]))
    # Keep existing user-management permissions and their group/user assignments.
    ContentType = apps.get_model("contenttypes", "ContentType")
    ContentType.objects.using(alias).filter(app_label="auth", model="user").update(app_label="accounts")


def restore_passwords(apps, schema_editor):
    alias = schema_editor.connection.alias
    User = apps.get_model("accounts", "User")
    LegacyAccount = apps.get_model("inventory", "LegacyAccount")
    LegacyAccount.objects.using(alias).bulk_create([
        LegacyAccount(user_id=user.pk, password=user.legacy_password)
        for user in User.objects.using(alias).exclude(legacy_password=None).iterator()
    ])
    ContentType = apps.get_model("contenttypes", "ContentType")
    ContentType.objects.using(alias).filter(app_label="accounts", model="user").update(app_label="auth")


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        ("inventory", "0005_legacyaccount"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]
    operations = [
        migrations.AddField(model_name="user", name="legacy_password", field=models.CharField(blank=True, max_length=200, null=True)),
        migrations.RunPython(move_passwords, restore_passwords),
    ]
