from datetime import timedelta
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone
from clinic import models as M


class Command(BaseCommand):
    help = "Preview expired imports, throttles, patient links and closed chat retention; --apply performs deletion."

    def add_arguments(self, p):
        p.add_argument("--apply", action="store_true")

    def handle(self, *args, **opts):
        now = timezone.now()
        days = settings.CHAT_RETENTION_DAYS
        chats = M.BotSession.objects.filter(
            updated_at__lt=now - timedelta(days=days)
        ).exclude(handover__status__in=["open", "assigned"])
        sets = [
            ("Expired imports", M.ImportBatch.objects.filter(expires__lt=now)),
            ("Expired patient links", M.PatientLink.objects.filter(expires__lt=now)),
            (
                "Old throttle buckets",
                M.Throttle.objects.filter(start__lt=now - timedelta(days=2)),
            ),
            ("Old closed chats", chats),
        ]
        for title, qs in sets:
            self.stdout.write(f"{title}: {qs.count()}")
            if opts["apply"]:
                qs.delete()
        self.stdout.write(
            "Applied."
            if opts["apply"]
            else "Preview only. Add --apply after reviewing your retention policy. Clinical and financial records are not deleted."
        )
