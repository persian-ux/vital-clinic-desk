import time
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections
from clinic.notifications import cycle
from clinic.locking import LocalLock


class Command(BaseCommand):
    help = "Process the database outbox once, or continuously every 20 seconds."

    def add_arguments(self, p):
        p.add_argument("--once", action="store_true")

    def handle(self, *args, **opts):
        if opts["once"]:
            self.stdout.write(f"Processed {cycle()} outbox records.")
            return
        try:
            with LocalLock(settings.BASE_DIR / ".run" / "worker.lock"):
                self.stdout.write(
                    "Notification worker running. Ctrl+C stops this worker."
                )
                while True:
                    close_old_connections()
                    cycle()
                    time.sleep(20)
        except KeyboardInterrupt:
            self.stdout.write("Worker stopped.")
        except RuntimeError as exc:
            raise CommandError(str(exc))
