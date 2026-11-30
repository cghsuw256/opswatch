from importlib import import_module
from unittest import skipIf

from django.apps import apps
from django.conf import settings
from django.core.management import call_command
from django.db import connection
from django.test import TransactionTestCase, override_settings

from operations.models import Employee


@skipIf(getattr(settings, "PATCHED_SITE", False), "requires config.settings")
@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class ContactMigrationTests(TransactionTestCase):
    contacts = (
        ("김서연", "seoyeon.kim"),
        ("이민준", "minjun.lee"),
        ("박도윤", "doyun.park"),
        ("최하린", "harin.choi"),
    )

    def migrate_contacts(self):
        migration = import_module("operations.migrations.0003_merge_legacy_contacts")
        with connection.schema_editor() as editor:
            migration.merge_legacy_contacts(apps, editor)

    def test_merges_duplicate_samples_and_preserves_other_contacts(self):
        call_command("seed_lab", keep_password=True, verbosity=0)
        Employee.objects.bulk_create([
            Employee(name=name, email=f"{local_part}@opswatch.lab", department="기존 부서")
            for name, local_part in self.contacts
        ])
        Employee.objects.create(name="김서연", email="another.kim@example.invalid", department="다른 부서")
        Employee.objects.create(name="별도 담당자", email="another@opswatch.lab", department="다른 부서")
        expected = list(Employee.objects.exclude(email__in=[
            f"{local_part}@opswatch.lab" for _, local_part in self.contacts
        ]).order_by("pk").values())

        self.migrate_contacts()
        self.migrate_contacts()
        for _ in range(2):
            call_command("seed_lab", keep_password=True, verbosity=0)

        self.assertEqual(list(Employee.objects.order_by("pk").values()), expected)
        response = self.client.get("/staff/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            set(response.context["employees"].values_list("pk", flat=True)),
            {row["id"] for row in expected},
        )

    def test_migrates_legacy_only_samples_in_place_before_seeding(self):
        originals = [
            Employee.objects.create(
                name=name, email=f"{local_part}@opswatch.lab",
                department="기존 부서", extension="1234", duty="기존 업무",
            )
            for name, local_part in self.contacts
        ]

        self.migrate_contacts()

        for original, (_, local_part) in zip(originals, self.contacts):
            original.refresh_from_db()
            self.assertEqual(original.email, f"{local_part}@example.invalid")
            self.assertEqual(original.department, "기존 부서")
            self.assertEqual(original.extension, "1234")
            self.assertEqual(original.duty, "기존 업무")
        for _ in range(2):
            call_command("seed_lab", keep_password=True, verbosity=0)
        self.assertEqual(
            set(Employee.objects.values_list("pk", "email")),
            {(original.pk, f"{local_part}@example.invalid")
             for original, (_, local_part) in zip(originals, self.contacts)},
        )
