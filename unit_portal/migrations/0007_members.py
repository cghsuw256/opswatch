import csv
from pathlib import Path

from django.db import migrations


def populate_members(apps, schema_editor):
    source = Path(__file__).resolve().parents[2] / "opt/opswatch/data/unit_members.csv"
    with source.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    with schema_editor.connection.cursor() as cursor:
        cursor.executemany(
            'INSERT INTO members ("계급", "이름", "전화번호", "주소", "이메일주소") '
            'VALUES (%s, %s, %s, %s, %s)',
            [(row["계급"], row["이름"], row["전화번호"], row["주소"], row["이메일주소"]) for row in rows],
        )


class Migration(migrations.Migration):
    dependencies = [("intranet", "0006_senior_officers")]
    operations = [
        migrations.RunSQL(
            'CREATE TABLE members ('
            '"계급" TEXT NOT NULL, "이름" TEXT NOT NULL UNIQUE, "전화번호" TEXT NOT NULL, '
            '"주소" TEXT NOT NULL, "이메일주소" TEXT NOT NULL)',
            reverse_sql="DROP TABLE members",
        ),
        migrations.RunPython(populate_members, migrations.RunPython.noop),
    ]
