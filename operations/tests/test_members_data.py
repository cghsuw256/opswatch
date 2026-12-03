import csv
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from django.db import connection
from django.test import TestCase

from operations.models import PatchedAccount


class MembersDataTests(TestCase):
    def test_members_match_csv_and_allow_updates(self):
        source = Path(__file__).resolve().parents[2] / "opt/opswatch/data/unit_members.csv"
        with source.open(encoding="utf-8-sig", newline="") as stream:
            expected = list(csv.reader(stream))
        with connection.cursor() as cursor:
            cursor.execute('SELECT "계급", "이름", "전화번호", "주소", "이메일주소" FROM members ORDER BY rowid')
            self.assertEqual([list(row) for row in cursor.fetchall()], expected[1:])
            cursor.execute('UPDATE members SET "전화번호" = %s WHERE "이름" = %s', ["010-0000-0000", "한서윤"])

            cursor.execute('SELECT "전화번호" FROM members WHERE "이름" = %s', ["한서윤"])
            self.assertEqual(cursor.fetchone(), ("010-0000-0000",))

    def test_people_page_reflects_member_updates_and_inserts(self):
        user = get_user_model().objects.create_user("viewer", password="Viewer-sample-1234")
        PatchedAccount.objects.create(user=user)
        client = Client()
        client.force_login(user)
        with connection.cursor() as cursor:
            cursor.execute('UPDATE members SET "계급"=%s, "전화번호"=%s, "주소"=%s, "이메일주소"=%s WHERE "이름"=%s', ["중위", "010-0000-0000", "변경 주소", "changed@example.invalid", "한서윤"])
            cursor.execute('INSERT INTO members ("계급", "이름", "전화번호", "주소", "이메일주소") VALUES (%s, %s, %s, %s, %s)', ["상병", "추가인원", "010-1111-1111", "실습 주소", "added@example.invalid"])
        response = client.get(reverse("intranet:people"))
        self.assertContains(response, "010-0000-0000")
        self.assertContains(response, "변경 주소")
        self.assertContains(response, "추가인원")
