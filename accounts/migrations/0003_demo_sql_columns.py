import django.contrib.auth.validators
import django.db.models.functions.datetime
import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_legacy_password"),
        ("inventory", "0006_remove_legacyaccount"),
    ]
    operations = [
        # Move the hash first so the plaintext column can take the name "password".
        migrations.AlterField(
            model_name="user", name="password",
            field=models.CharField(db_column="patched_password", default="!", db_default="!", max_length=128, verbose_name="password"),
        ),
        migrations.AlterField(
            model_name="user", name="legacy_password",
            field=models.CharField(blank=True, db_column="password", max_length=200, null=True),
        ),
        migrations.AlterField(
            model_name="user", name="username",
            field=models.CharField(db_column="account", error_messages={"unique": "A user with that username already exists."}, help_text="Required. 150 characters or fewer. Letters, digits and @/./+/-/_ only.", max_length=150, unique=True, validators=[django.contrib.auth.validators.UnicodeUsernameValidator()], verbose_name="username"),
        ),
        migrations.AlterField(
            model_name="user", name="first_name",
            field=models.CharField(blank=True, default="", db_default="", max_length=150, verbose_name="first name"),
        ),
        migrations.AlterField(
            model_name="user", name="last_name",
            field=models.CharField(blank=True, default="", db_default="", max_length=150, verbose_name="last name"),
        ),
        migrations.AlterField(
            model_name="user", name="email",
            field=models.EmailField(blank=True, default="", db_default="", max_length=254, verbose_name="email address"),
        ),
        migrations.AlterField(
            model_name="user", name="is_superuser",
            field=models.BooleanField(db_default=False, default=False, help_text="Designates that this user has all permissions without explicitly assigning them.", verbose_name="superuser status"),
        ),
        migrations.AlterField(
            model_name="user", name="is_staff",
            field=models.BooleanField(db_default=False, default=False, help_text="Designates whether the user can log into this admin site.", verbose_name="staff status"),
        ),
        migrations.AlterField(
            model_name="user", name="is_active",
            field=models.BooleanField(db_default=True, default=True, help_text="Designates whether this user should be treated as active. Unselect this instead of deleting accounts.", verbose_name="active"),
        ),
        migrations.AlterField(
            model_name="user", name="date_joined",
            field=models.DateTimeField(db_default=django.db.models.functions.datetime.Now(), default=django.utils.timezone.now, verbose_name="date joined"),
        ),
    ]
