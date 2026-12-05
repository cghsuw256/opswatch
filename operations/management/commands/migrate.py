from django.core.management.base import CommandError
from django.core.management.commands.migrate import Command as MigrateCommand
from django.db import connections
from django.db.migrations.recorder import MigrationRecorder


class Command(MigrateCommand):
    def handle(self, *args, **options):
        connection = connections[options["database"]]
        recorder = MigrationRecorder(connection)
        applied = recorder.applied_migrations()
        initial = ("accounts", "0001_initial")
        if initial not in applied and "auth_user" in connection.introspection.table_names():
            if ("auth", "0012_alter_user_first_name_max_length") not in applied:
                raise CommandError("Upgrade Django auth migrations before adopting auth_user.")
            if options.get("plan") or options.get("check_unapplied"):
                raise CommandError("Run migrate without --plan/--check once to adopt existing auth_user.")
            # Only the model's owner changes. The table, IDs and M2M tables stay intact.
            recorder.record_applied(*initial)
            self.stdout.write("Adopted existing auth_user as accounts.User.")
        return super().handle(*args, **options)
