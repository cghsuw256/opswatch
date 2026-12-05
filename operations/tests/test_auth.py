from unittest import skipIf

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.core.management import call_command
from django.test import Client, TestCase, override_settings

from operations.models import Employee


@skipIf(getattr(settings, "PATCHED_SITE", False), "requires config.settings")
@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class AuthTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_lab", verbosity=0)

    def test_login_failure_message(self):
        response = self.client.post("/login/", {"username": "maint", "password": "wrong"})
        self.assertEqual(response.status_code, 400)
        self.assertIs(response.json()["success"], False)
        self.assertEqual(response.json()["message"], "계정 또는 비밀번호가 올바르지 않습니다.")

    def test_login_success(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.get("/login/")
        csrf_token = self.client.cookies[settings.CSRF_COOKIE_NAME].value
        response = self.client.post(
            "/login/", {"username": "maint", "password": "maint123"},
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIs(response.json()["success"], True)
        self.assertEqual(response.json()["redirect_url"], "/")
        self.assertIn("sessionid", response.cookies)
        self.assertIn(settings.CSRF_COOKIE_NAME, response.cookies)
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_maint_rejects_patched_password_and_inactive_user(self):
        response = self.client.post("/login/", {"username": "maint", "password": "maintmaint1234"})
        self.assertEqual(response.status_code, 400)
        get_user_model().objects.filter(username="maint").update(is_active=False)
        response = self.client.post("/login/", {"username": "maint", "password": "maint123"})
        self.assertEqual(response.status_code, 400)

    def test_repeated_failures_do_not_lock_account(self):
        for _ in range(8):
            failed = self.client.post("/login/", {"username": "maint", "password": "nope"})
            self.assertEqual(failed.status_code, 400)
            self.assertIs(failed.json()["success"], False)
        success = self.client.post("/login/", {"username": "maint", "password": "maint123"})
        self.assertEqual(success.status_code, 200)
        self.assertIs(success.json()["success"], True)
        self.assertEqual(success.json()["redirect_url"], "/")

    def test_logout_requires_post(self):
        self.client.login(username="maint", password="maint123")
        get_response = self.client.get("/logout/")
        self.assertEqual(get_response.status_code, 405)
        post_response = self.client.post("/logout/")
        self.assertEqual(post_response.status_code, 302)
        self.assertEqual(post_response["Location"], "/login/")
        self.assertRedirects(self.client.get("/"), "/login/?next=/")

    def test_seed_is_idempotent(self):
        employees = list(Employee.objects.order_by("pk").values())
        call_command("seed_lab", verbosity=0)
        user = get_user_model().objects.get(username="maint")
        self.assertTrue(user.check_password("maintmaint1234"))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.has_perm("inventory.run_diagnostics"))
        self.assertEqual(Employee.objects.filter(login_id="maint").count(), 1)
        self.assertEqual(list(Employee.objects.order_by("pk").values()), employees)

    def test_plaintext_credentials_are_independent_of_patched_hash(self):
        user = get_user_model().objects.get(username="maint")
        patched_hash = user.password
        self.assertEqual(user.legacy_password, "maint123")
        user.legacy_password = "Changed-legacy-1234"
        user.save(update_fields=["legacy_password"])
        self.assertIsNone(authenticate(account="maint", password="maint123"))
        self.assertEqual(authenticate(account="maint", password=user.legacy_password).pk, user.pk)
        self.assertIsNone(authenticate(account="missing", password=user.legacy_password))
        self.assertIsNone(authenticate(account="maint", password=None))
        user.refresh_from_db()
        self.assertEqual(user.password, patched_hash)
        call_command("seed_lab", keep_password=True, verbosity=0)
        user.refresh_from_db()
        self.assertEqual(user.legacy_password, "Changed-legacy-1234")
        self.assertEqual(user.password, patched_hash)

    def test_hash_only_account_cannot_log_in(self):
        get_user_model().objects.create_user("hash-only", password="Example-1234")
        self.assertIsNone(authenticate(account="hash-only", password="Example-1234"))

    def test_legacy_password_change_rejects_wrong_and_reused_passwords(self):
        self.client.login(username="minjun", password="opswatch123456")
        for old, new in (("wrong", "Changed-legacy-1234"), ("opswatch123456", "opswatch123456")):
            response = self.client.post("/me/password/", {
                "old_password": old, "new_password1": new, "new_password2": new,
            })
            self.assertEqual(response.status_code, 400)
        self.assertEqual(get_user_model().objects.get(username="minjun").legacy_password, "opswatch123456")

    def test_seed_upgrades_only_old_legacy_default_with_keep_password(self):
        known = get_user_model().objects.get(username="minjun")
        changed = get_user_model().objects.get(username="harin")
        known.legacy_password = "LabAccess!2026"
        known.save(update_fields=["legacy_password"])
        changed.legacy_password = "Changed-custom-1234"
        changed.save(update_fields=["legacy_password"])
        known_hash = known.password
        changed_hash = changed.password
        call_command("seed_lab", keep_password=True, verbosity=0)
        known.refresh_from_db()
        changed.refresh_from_db()
        self.assertEqual(known.legacy_password, "opswatch123456")
        self.assertEqual(changed.legacy_password, "Changed-custom-1234")
        self.assertEqual(known.password, known_hash)
        self.assertEqual(changed.password, changed_hash)
