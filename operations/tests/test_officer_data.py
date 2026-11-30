from importlib import import_module

from django.apps import apps
from django.db import connection
from django.test import TestCase

from operations.models import Employee
from unit_portal.models import Profile


class OfficerDataTests(TestCase):
    def test_officers_are_in_both_directories_without_duplicates_or_login_access(self):
        migration = import_module("unit_portal.migrations.0006_senior_officers")
        migration.add_officers(apps, connection.schema_editor())
        migration.add_officers(apps, connection.schema_editor())
        for identifier, name, rank, department, extension in migration.OFFICERS:
            email = f"{identifier}@officer.example.invalid"
            profile = Profile.objects.get(email=email)
            employee = Employee.objects.get(email=email)
            self.assertEqual((profile.name, profile.title, profile.ext), (name, rank, extension))
            self.assertEqual((employee.name, employee.title, employee.department), (name, rank, department))
            self.assertFalse(profile.user.is_active)
            self.assertFalse(profile.user.has_usable_password())
            self.assertEqual(profile.role, "user")
            self.assertEqual(employee.login_id, "")
        response = self.client.get("/staff/")
        for rank in ("소령", "중령", "대령"):
            self.assertContains(response, rank)
