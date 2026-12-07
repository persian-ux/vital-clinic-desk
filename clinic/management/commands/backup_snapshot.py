from django.core.management.base import BaseCommand
from clinic.backup import make_backup


class Command(BaseCommand):
    help = "Create an authenticated encrypted database+private-media backup using BACKUP_KEY."

    def add_arguments(self, p):
        p.add_argument("--output", required=True)

    def handle(self, *args, **o):
        self.stdout.write("Encrypted backup created: " + str(make_backup(o["output"])))
