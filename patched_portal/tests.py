from datetime import timedelta
from io import StringIO
from unittest import skipUnless
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from operations.models import Employee, Inspection, PatchedAccount, Server


@skipUnless(getattr(settings, "PATCHED_SITE", False), "requires config.patched")
@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class PatchedSiteTests(TestCase):
    password = "Unique-range-43-to-provision"

    @classmethod
    def setUpTestData(cls):
        cls.operator = get_user_model().objects.create_user("operator_a", password=cls.password)
        cls.reader = get_user_model().objects.create_user("reader_a")
        PatchedAccount.objects.bulk_create([
            PatchedAccount(user=cls.operator), PatchedAccount(user=cls.reader),
        ])
        cls.operator.user_permissions.add(Permission.objects.get(
            content_type__app_label="inventory", codename="run_diagnostics",
        ))

    def test_legacy_paths_absent_even_with_session(self):
        self.client.force_login(self.operator)
        for path in ("/dev/setting", "/api/internal/metadata/", "/api/internal/diagnose/",
                     "/ops/assistant/", "/api/internal/assistant/"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)
                self.assertEqual(self.client.post(path).status_code, 404)

    def test_settings_route_is_absent_for_every_role(self):
        path = "/admin/setting"
        self.assertEqual(self.client.get(path).status_code, 404)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(path).status_code, 404)
        profile = self.operator.profile
        profile.role = "admin"
        profile.save(update_fields=["role"])
        self.client.force_login(self.operator)
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.post(path).status_code, 404)

    def test_login_rejects_external_return_url(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.get("/login/")
        csrf_token = self.client.cookies[settings.CSRF_COOKIE_NAME].value
        response = self.client.post("/login/", {
            "username": self.operator.username,
            "password": self.password,
            "next": "//example.invalid/",
        }, HTTP_X_CSRFTOKEN=csrf_token)
        self.assertEqual(response.status_code, 200)
        self.assertIs(response.json()["success"], True)
        self.assertEqual(response.json()["redirect_url"], "/")
        self.assertIn(settings.SESSION_COOKIE_NAME, response.cookies)
        self.assertIn(settings.CSRF_COOKIE_NAME, response.cookies)

    def test_public_directory_keeps_rank_but_not_authentication_fields(self):
        Employee.objects.create(name="정지훈", department="운영", title="중사", extension="4511",
                                login_id="private-user-id", duty="private staff note",
                                email="private-contact@example.invalid")
        response = self.client.get("/staff/")
        self.assertContains(response, "계급·직급")
        self.assertContains(response, "중사")
        self.assertContains(response, "7급 군무원")
        for value in ("private-user-id", "private staff note", "private-contact@example.invalid", "콘솔 ID"):
            self.assertNotContains(response, value)

    @patch("patched_portal.views.time", return_value=125)
    def test_login_limit_applies_across_accounts_and_expires(self, clock):
        for attempt in range(5):
            response = self.client.post("/login/", {"username": f"unknown{attempt}", "password": "incorrect-password"},
                                        HTTP_X_FORWARDED_FOR=f"192.0.2.{attempt + 1}")
            self.assertEqual(response.status_code, 400)
            self.assertIs(response.json()["success"], False)
            self.assertEqual(response.json()["remaining_attempts"], 4 - attempt)
            self.assertIn(f"남은 시도 {4 - attempt}회", response.json()["message"])
            self.assertIn("올바르지 않습니다", response.json()["message"])
        credentials = {"username": self.operator.username, "password": self.password}
        blocked = Client().post("/login/", credentials)
        self.assertEqual(blocked.status_code, 400)
        self.assertIs(blocked.json()["success"], False)
        self.assertIn("시도가 너무 많습니다", blocked.json()["message"])
        self.assertEqual(blocked.json()["remaining_attempts"], 0)
        self.assertNotIn(settings.SESSION_COOKIE_NAME, blocked.cookies)
        self.assertEqual(blocked["Retry-After"], "55")
        clock.return_value = 180
        response = self.client.post("/login/", credentials)
        self.assertEqual(response.status_code, 200)
        self.assertIs(response.json()["success"], True)
        self.assertEqual(response.json()["redirect_url"], "/")
        self.assertIn(settings.SESSION_COOKIE_NAME, response.cookies)

    def test_diagnostics_requires_session_permission_and_csrf(self):
        path = "/admin/diagnostics/"
        self.assertRedirects(self.client.get(path), "/login/?next=/admin/diagnostics/")
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(path).status_code, 403)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.operator)
        page = client.get(path)
        token = page.cookies["intranet_csrf"].value
        self.assertEqual(client.post(path, {"server": 1}).status_code, 403)
        invalid = client.post(path, {"server": 999999, "csrfmiddlewaretoken": token})
        self.assertEqual(invalid.status_code, 400)
        self.assertTrue(invalid.context["form"].has_error("server", "invalid_choice"))

        host = Server.objects.create(hostname="lookup.example.invalid", cpu_percent=0, memory_percent=0)
        now = timezone.now()
        Inspection.objects.create(server=host, inspected_at=now - timedelta(hours=1), summary="이전 기록")
        Inspection.objects.create(server=host, inspected_at=now, summary="최신 기록", detail="<b>기록 내용</b>")
        result = client.post(path, {"server": host.pk, "csrfmiddlewaretoken": token})
        self.assertContains(result, host.hostname)
        self.assertContains(result, "최신 기록")
        self.assertContains(result, "&lt;b&gt;기록 내용&lt;/b&gt;")
        self.assertNotContains(result, "이전 기록")

    def test_create_operator_enforces_policy_and_displays_civilian_grade(self):
        args = ("supporter", "--name", "최보라", "--rank", "8급 군무원", "--diagnostics")
        with patch("patched_portal.management.commands.create_operator.getpass", return_value="12345678"):
            with self.assertRaises(CommandError):
                call_command("create_operator", *args, stdout=StringIO())
        self.assertFalse(get_user_model().objects.filter(username="supporter").exists())
        with patch("patched_portal.management.commands.create_operator.getpass", return_value=self.password):
            call_command("create_operator", *args, stdout=StringIO())
        login_response = self.client.post("/login/", {"username": "supporter", "password": self.password})
        self.assertEqual(login_response.status_code, 200)
        self.assertIs(login_response.json()["success"], True)
        response = self.client.get(login_response.json()["redirect_url"])
        self.assertContains(response, "8급 군무원 최보라")
        self.assertEqual(self.client.get("/admin/diagnostics/").status_code, 200)

    def test_short_password_is_rejected_even_if_credentials_match(self):
        user = get_user_model().objects.create_user("short-password-user", password="short123")
        response = self.client.post("/login/", {"username": user.username, "password": "short123"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("14자 이상", response.json()["message"])
        self.assertEqual(response.json()["remaining_attempts"], 4)
        self.assertNotIn(settings.SESSION_COOKIE_NAME, response.cookies)

    def test_named_directory_accounts_have_14_character_passwords(self):
        with override_settings(PATCHED_SITE=False):
            call_command("seed_lab", keep_password=True, verbosity=0)
        password = "opswatch123456"
        self.assertEqual(len(password), 14)
        user = get_user_model().objects.get(username="minjun")
        from django.contrib.auth import password_validation
        password_validation.validate_password(password, user)
        response = self.client.post("/login/", {"username": user.username, "password": password})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["success"])
        self.assertEqual(self.client.get("/admin/diagnostics/").status_code, 200)
        self.assertContains(self.client.get("/"), "이민준")
        for username, name in (("harin", "최하린"), ("seoyeon", "김서연")):
            self.client.logout()
            response = self.client.post("/login/", {"username": username, "password": password})
            self.assertEqual(response.status_code, 200)
            self.assertContains(self.client.get("/"), name)
            self.assertEqual(self.client.get("/admin/diagnostics/").status_code, 403)
            employee = Employee.objects.get(login_id=username)
            self.assertEqual(employee.name, name)
        old_default_user = get_user_model().objects.get(username="harin")
        old_default_user.set_password("LabAccess!2026")
        old_default_user.save(update_fields=["password"])
        user.set_password("Changed-password-2026!")
        user.save()
        with override_settings(PATCHED_SITE=False):
            call_command("seed_lab", keep_password=True, verbosity=0)
        user.refresh_from_db()
        self.assertTrue(user.check_password("Changed-password-2026!"))
        old_default_user.refresh_from_db()
        self.assertTrue(old_default_user.check_password(password))

    def test_maint_password_migrates_and_is_accepted_on_patched_site(self):
        user = get_user_model().objects.create_user("maint", password="maint123")
        with override_settings(PATCHED_SITE=False):
            call_command("seed_lab", keep_password=True, verbosity=0)
        response = self.client.post("/login/", {"username": "maint", "password": "maint123"})
        self.assertEqual(response.status_code, 400)
        response = self.client.post("/login/", {"username": "maint", "password": "maintmaint1234"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("intranet_sessionid", response.cookies)
        self.assertNotIn("sessionid", response.cookies)
        user.refresh_from_db()
        self.assertTrue(user.check_password("maintmaint1234"))

    def test_inserted_account_can_only_log_in_on_legacy_site(self):
        # Simulate an auth_user row inserted outside approved provisioning.
        user = get_user_model()(username="unprovisioned", password=make_password(self.password),
                                legacy_password=self.password, is_active=True, is_staff=True, is_superuser=True)
        get_user_model().objects.bulk_create([user])
        with override_settings(
            ROOT_URLCONF="config.urls",
            AUTHENTICATION_BACKENDS=["operations.auth_backends.LegacyLabBackend"],
        ):
            legacy = Client()
            response = legacy.post("/login/", {"username": user.username, "password": self.password})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json()["success"])
        response = self.client.post("/login/", {"username": user.username, "password": self.password})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["success"])
        self.assertNotIn(settings.SESSION_COOKIE_NAME, response.cookies)
        self.assertRedirects(self.client.get("/"), "/login/?next=/")

    def test_revoked_approval_invalidates_existing_session(self):
        response = self.client.post("/login/", {
            "username": self.operator.username, "password": self.password,
        })
        self.assertTrue(response.json()["success"])
        PatchedAccount.objects.filter(user=self.operator).delete()
        self.assertRedirects(self.client.get("/"), "/login/?next=/")
