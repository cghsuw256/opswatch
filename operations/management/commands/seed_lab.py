from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.contrib.auth.models import Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from operations.auth_backends import LEGACY_MAINT_PASSWORD, MAINT_USERNAME, PATCHED_MAINT_PASSWORD
from operations.models import Employee, Inspection, PatchedAccount, Server
from unit_portal.approvals import seed_example_approval
from unit_portal.models import Notice, Profile

# Fictional credentials for the local demonstration.
ROSTER_PASSWORD = "opswatch123456"
PREVIOUS_ROSTER_PASSWORD = "LabAccess!2026"


class Command(BaseCommand):
    help = "Seed local legacy accounts, contacts, and operations examples."

    def add_arguments(self, parser):
        parser.add_argument("--keep-password", action="store_true")

    @transaction.atomic
    def handle(self, *args, keep_password, **options):
        if getattr(settings, "PATCHED_SITE", False):
            raise CommandError("Use --settings=config.settings for legacy presentation data.")

        maint_user, created = get_user_model().objects.update_or_create(
            username=MAINT_USERNAME,
            defaults={"first_name": "도윤", "last_name": "박", "is_staff": False, "is_superuser": False},
        )
        if created or not keep_password or check_password(LEGACY_MAINT_PASSWORD, maint_user.password):
            maint_user.set_password(PATCHED_MAINT_PASSWORD)
            maint_user.save(update_fields=["password"])
        if maint_user.legacy_password is None or not keep_password:
            maint_user.legacy_password = LEGACY_MAINT_PASSWORD
            maint_user.save(update_fields=["legacy_password"])
        PatchedAccount.objects.get_or_create(user=maint_user)
        maint_user.user_permissions.add(Permission.objects.get(
            content_type__app_label="inventory",
            content_type__model="server",
            codename="run_diagnostics",
        ))
        # Replace the generic verification login with named directory personnel.
        get_user_model().objects.filter(
            username="verify14", first_name="인증", last_name="테스트",
        ).update(is_active=False)
        seed_example_approval(maint_user)
        for username, name, department, title, local_part, extension, diagnostics in (
            ("seoyeon", "김서연", "인력관리", "8급 군무원", "seoyeon.kim", "4102", False),
            ("minjun", "이민준", "체계운영", "선임", "minjun.lee", "4307", True),
            ("harin", "최하린", "상황실", "하사", "harin.choi", "4408", False),
        ):
            email = f"{local_part}@example.invalid"
            employee, _ = Employee.objects.get_or_create(email=email, defaults={
                "name": name, "department": department, "title": title, "extension": extension,
            })
            employee.login_id = username
            employee.save(update_fields=["login_id"])
            user, created = get_user_model().objects.get_or_create(
                username=username, defaults={"first_name": name[1:], "last_name": name[0], "email": email},
            )
            if created or not keep_password or check_password(PREVIOUS_ROSTER_PASSWORD, user.password):
                user.set_password(ROSTER_PASSWORD)
                user.save(update_fields=["password"])
            if user.legacy_password is None or not keep_password or user.legacy_password == PREVIOUS_ROSTER_PASSWORD:
                user.legacy_password = ROSTER_PASSWORD
                user.save(update_fields=["legacy_password"])
            PatchedAccount.objects.get_or_create(user=user)
            Profile.objects.update_or_create(user=user, defaults={
                "name": employee.name, "dept": employee.department, "title": employee.title,
                "email": employee.email, "ext": employee.extension[:6],
            })
            if diagnostics:
                user.user_permissions.add(Permission.objects.get(
                    content_type__app_label="inventory", content_type__model="server",
                    codename="run_diagnostics",
                ))
            seed_example_approval(user)

        for hostname, address, role, status, cpu, memory, rack, inspector, summary, detail, passed in (
            ("web-01.lab.local", "192.0.2.11", "웹 프론트", Server.STATUS_OK, 23, 41, "LAB-RACK-A",
             "이민준", "TLS 인증서 만료일 확인", "실습용 인증서 점검 기록입니다.", True),
            ("db-01.lab.local", "192.0.2.12", "데이터베이스", Server.STATUS_WARN, 61, 74, "LAB-RACK-A",
             "박도윤", "디스크 사용률 주의", "실습용 저장 기록입니다.", False),
            ("mon-01.lab.local", "192.0.2.13", "모니터링", Server.STATUS_OK, 12, 28, "LAB-RACK-B",
             "최하린", "헬스체크 정상", "실습용 상태 기록입니다.", True),
        ):
            server, _ = Server.objects.get_or_create(hostname=hostname, defaults={
                "address": address, "role": role, "status": status, "cpu_percent": cpu,
                "memory_percent": memory, "location": rack, "seed_metrics": False,
            })
            Inspection.objects.get_or_create(server=server, summary=summary, defaults={
                "inspected_at": timezone.now(), "inspector_name": inspector,
                "detail": detail, "passed": passed,
            })

        Employee.objects.update_or_create(
            email="doyun.park@example.invalid",
            defaults={
                "name": "박도윤",
                "department": "망당직",
                "title": "상사",
                "login_id": MAINT_USERNAME,
                "extension": "4501",
                "duty": "야간 장애 접수",
            },
        )
        Notice.objects.update_or_create(
            title="당직 인수인계",
            defaults={
                "body": (
                    "야간 당직 교대 전에 확인해 주세요.\n"
                    "기존 관리 설정 샘플은 /admin/setting 에서 확인할 수 있습니다."
                ),
                "author": maint_user,
                "pinned": True,
                "only_username": MAINT_USERNAME,
            },
        )

        if options["verbosity"]:
            self.stdout.write(self.style.SUCCESS("Legacy presentation data is ready (fake data only)."))
