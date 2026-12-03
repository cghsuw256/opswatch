from django.contrib.auth import get_user_model
from django.db import connection, transaction

from django.core.exceptions import ObjectDoesNotExist

from operations.models import Employee

from .models import Profile


def get_profile(user):
    try:
        profile = user.profile
        if profile.legacy_id is None and (not profile.dept or profile.name in (user.get_username(), user.get_full_name())):
            employee = Employee.objects.filter(login_id=user.get_username()).first()
            if employee:
                changed = []
                for field, value in {"name": employee.name, "dept": employee.department, "title": employee.title, "email": employee.email, "ext": employee.extension[:6]}.items():
                    if not getattr(profile, field) or (field == "name" and profile.name in (user.get_username(), user.get_full_name())):
                        setattr(profile, field, value)
                        changed.append(field)
                if changed:
                    profile.save(update_fields=changed)
        return profile
    except ObjectDoesNotExist:
        employee = Employee.objects.filter(login_id=user.get_username()).first()
        defaults = {"name": user.get_full_name() or user.get_username(), "email": user.email}
        if employee:
            defaults.update(name=employee.name, dept=employee.department, title=employee.title, email=employee.email, ext=employee.extension[:6])
        profile, _ = Profile.objects.get_or_create(user=user, defaults=defaults)
        return profile


def sync_members():
    with connection.cursor() as cursor:
        cursor.execute('SELECT "계급", "이름", "전화번호", "주소", "이메일주소" FROM members ORDER BY rowid')
        rows = cursor.fetchall()
    names = [name for _, name, *_ in rows]
    with transaction.atomic():
        stale = Profile.objects.filter(user__username__startswith="member-").exclude(name__in=names)
        get_user_model().objects.filter(pk__in=stale.values("user_id")).delete()
        for rank, name, phone, address, email in rows:
            profile = (
                Profile.objects.filter(name=name).order_by("pk").first()
                or Profile.objects.filter(user__username=f"member-{name}").first()
            )
            if profile is None:
                user = get_user_model().objects.create(username=f"member-{name}", is_active=False, password="!")
                profile = Profile.objects.get(user=user)
            profile.name, profile.title, profile.phone, profile.dept, profile.email = name, rank, phone, address, email
            profile.save(update_fields=["name", "title", "phone", "dept", "email"])
