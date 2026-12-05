"""Fictional field-grade officers for the local training directory."""
from django.conf import settings
from django.db import migrations


OFFICERS = (
    ("major-kim", "김태준", "소령", "작전과", "4601"),
    ("major-lee", "이수빈", "소령", "정보통신과", "4602"),
    ("ltcol-park", "박지환", "중령", "교육훈련과", "4611"),
    ("ltcol-jung", "정하윤", "중령", "군수과", "4612"),
    ("colonel-choi", "최성훈", "대령", "연대본부", "4621"),
    ("colonel-han", "한유정", "대령", "참모부", "4622"),
)


def add_officers(apps, schema_editor):
    alias = schema_editor.connection.alias
    users = apps.get_model(settings.AUTH_USER_MODEL).objects.using(alias)
    profiles = apps.get_model("intranet", "Profile").objects.using(alias)
    employees = apps.get_model("inventory", "Employee").objects.using(alias)
    for index, (identifier, name, rank, department, extension) in enumerate(OFFICERS, 1):
        email = f"{identifier}@officer.example.invalid"
        user, _ = users.get_or_create(
            username=f"example-officer-{identifier}",
            defaults={"is_active": False, "password": "!"},
        )
        profiles.get_or_create(user=user, defaults={
            "name": name, "title": rank, "dept": department,
            "email": email, "phone": f"010-0000-{index:04d}", "ext": extension,
        })
        employees.get_or_create(email=email, defaults={
            "name": name, "title": rank, "department": department,
            "extension": extension, "duty": "교육용 가상 인물",
        })


class Migration(migrations.Migration):
    dependencies = [
        ("intranet", "0005_example_records"),
        ("inventory", "0003_merge_legacy_contacts"),
    ]
    operations = [migrations.RunPython(add_officers, migrations.RunPython.noop)]
