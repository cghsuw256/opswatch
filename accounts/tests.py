from io import StringIO

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.hashers import make_password
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.recorder import MigrationRecorder
from django.test import TestCase, TransactionTestCase, override_settings


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class UserUpgradeTests(TransactionTestCase):
    def test_existing_table_adoption_preserves_passwords_and_relations(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        previous = [target for target in latest if target[0] not in {"accounts", "inventory"}]
        previous += [("accounts", "0001_initial"), ("inventory", "0005_legacyaccount")]
        try:
            executor.migrate(previous)
            apps = executor.loader.project_state(previous).apps
            User = apps.get_model("accounts", "User")
            LegacyAccount = apps.get_model("inventory", "LegacyAccount")
            Group = apps.get_model("auth", "Group")
            Permission = apps.get_model("auth", "Permission")
            ContentType = apps.get_model("contenttypes", "ContentType")
            Profile = apps.get_model("intranet", "Profile")
            PatchedAccount = apps.get_model("inventory", "PatchedAccount")
            patched_hash = make_password("Patched-secret-2026")
            user = User.objects.create(username="upgrade-user", password=patched_hash)
            hash_only = User.objects.create(username="hash-only-upgrade", password=patched_hash)
            LegacyAccount.objects.create(user_id=user.pk, password="Legacy-secret-1234")
            Profile.objects.create(user_id=user.pk, name="Upgrade profile")
            PatchedAccount.objects.create(user_id=user.pk)
            group = Group.objects.create(name="upgrade-group")
            user.groups.add(group)
            content_type, _ = ContentType.objects.get_or_create(app_label="auth", model="user")
            permission, _ = Permission.objects.get_or_create(
                content_type=content_type, codename="change_user", defaults={"name": "Can change user"},
            )
            user.user_permissions.add(permission)
            group.permissions.add(permission)
            # Simulate a DB predating AUTH_USER_MODEL=accounts.User; migrate must adopt it.
            MigrationRecorder(connection).record_unapplied("accounts", "0001_initial")
            call_command("migrate", verbosity=0, interactive=False, stdout=StringIO())
            migrated = get_user_model().objects.get(pk=user.pk)
            self.assertEqual(migrated.username, "upgrade-user")
            self.assertEqual(migrated.password, patched_hash)
            self.assertEqual(migrated.legacy_password, "Legacy-secret-1234")
            self.assertEqual(migrated.profile.name, "Upgrade profile")
            self.assertTrue(migrated.groups.filter(pk=group.pk).exists())
            self.assertTrue(migrated.user_permissions.filter(pk=permission.pk).exists())
            self.assertTrue(migrated.has_perm("accounts.change_user"))
            self.assertTrue(PatchedAccount.objects.filter(user_id=user.pk).exists())
            self.assertIsNone(get_user_model().objects.get(pk=hash_only.pk).legacy_password)
            self.assertNotIn("inventory_legacyaccount", connection.introspection.table_names())
            with connection.cursor() as cursor:
                columns = {column.name for column in connection.introspection.get_table_description(cursor, "auth_user")}
            self.assertTrue({"account", "password", "patched_password"}.issubset(columns))
        finally:
            MigrationExecutor(connection).migrate(latest)


@override_settings(
    PATCHED_SITE=False, ROOT_URLCONF="config.urls",
    AUTHENTICATION_BACKENDS=["operations.auth_backends.LegacyLabBackend"],
)
class SqlAccountTests(TestCase):
    def test_two_column_insert_creates_only_a_legacy_login(self):
        with connection.cursor() as cursor:
            cursor.execute("INSERT INTO auth_user (account, password) VALUES ('demo', 'demo1234');")
        user = get_user_model().objects.get(username="demo")
        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.has_usable_password())
        failed = self.client.post("/login/", {"username": "demo", "password": "wrong"})
        self.assertEqual(failed.status_code, 400)
        response = self.client.post("/login/", {"username": "demo", "password": "demo1234"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["success"])
        self.assertEqual(self.client.get("/").status_code, 200)
        with override_settings(
            PATCHED_SITE=True, AUTHENTICATION_BACKENDS=["operations.auth_backends.PatchedLabBackend"],
        ):
            self.assertIsNone(authenticate(username="demo", password="demo1234"))
