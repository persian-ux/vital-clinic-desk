from django.core.management.base import BaseCommand
from clinic.backup import restore_backup


class Command(BaseCommand):
    help = "Restore ONLY into a separate empty vital_restore_* database, with explicit name confirmation."

    def add_arguments(self, p):
        p.add_argument("--input", required=True)
        p.add_argument("--database", required=True)
        p.add_argument("--media-output", required=True)
        p.add_argument("--confirm", required=True)

    def handle(self, *args, **o):
        self.stdout.write(
            "Restored disposable database: "
            + restore_backup(o["input"], o["database"], o["media_output"], o["confirm"])
        )
