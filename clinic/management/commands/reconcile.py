from datetime import timedelta
from django.core.management.base import BaseCommand, CommandError
from django.db.models import F, Q
from django.utils import timezone
from django.apps import apps
from clinic import models as M, services as S


class Command(BaseCommand):
    help = "Read-only check for overlaps, cross-clinic relationships, invalid reminders and billing inconsistencies."

    def handle(self, *args, **opts):
        problems = []
        active = M.Appointment.objects.filter(status__in=S.BLOCKING)
        for a in active.iterator():
            conflicts = active.filter(
                organisation=a.organisation,
                pk__gt=a.pk,
                blocked_start__lt=a.blocked_end,
                blocked_end__gt=a.blocked_start,
            )
            resource = Q(doctor=a.doctor)
            if a.room_id:
                resource |= Q(room_id=a.room_id)
            for b in conflicts.filter(resource):
                problems.append(f"Appointment overlap: {a.pk}, {b.pk}")
        for model in apps.get_app_config("clinic").get_models():
            if not issubclass(model, M.Owned):
                continue
            for field in model._meta.fields:
                if getattr(field, "many_to_one", False) and issubclass(
                    field.related_model, M.Owned
                ):
                    bad = (
                        model.objects.exclude(
                            **{field.name + "__organisation_id": F("organisation_id")}
                        )
                        .filter(**{field.name + "__isnull": False})
                        .count()
                    )
                    if bad:
                        problems.append(
                            f"{model.__name__}.{field.name}: {bad} cross-clinic references"
                        )
        for msg in M.Outbox.objects.filter(
            status__in=["pending", "retry"]
        ).select_related("appointment"):
            if msg.appointment_id and (
                msg.appointment.revision != msg.revision
                or msg.appointment.status != "confirmed"
            ):
                problems.append(f"Obsolete pending reminder: {msg.pk}")
        stale = M.Outbox.objects.filter(
            status="processing", lease_at__lt=timezone.now() - timedelta(minutes=5)
        ).count()
        if stale:
            problems.append(f"{stale} expired worker leases")
        for i in M.Invoice.objects.all():
            if (
                i.credited > i.total
                or i.refunded > i.paid
                or i.balance < -(i.paid - i.refunded)
            ):
                problems.append(f"Invoice arithmetic inconsistency: {i.pk}")
        if problems:
            for problem in problems:
                self.stdout.write(problem)
            raise CommandError(
                f"{len(problems)} issue(s) detected. No records were changed."
            )
        self.stdout.write(
            self.style.SUCCESS(
                "PASS: no conflicting bookings, cross-clinic references, stale reminders or billing inconsistencies."
            )
        )
