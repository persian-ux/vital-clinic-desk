import uuid, hashlib, hmac, json
from datetime import timedelta, datetime, time
from zoneinfo import ZoneInfo
import requests
from django.conf import settings
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.core.mail import send_mail
from django.utils import timezone
from . import models as M


class Unconfigured(Exception):
    pass


class Uncertain(Exception):
    pass


def valid_message(msg):
    p = msg.patient
    if not p.active or not msg.organisation.writable or p.channel != msg.channel:
        return False
    if msg.purpose == "recall":
        return (
            p.recall_consent
            and msg.recall_id
            and msg.recall.status in ["approved", "due", "contacted"]
            and bool(msg.recall.approved_at)
        )
    if not p.appointment_consent:
        return False
    return bool(
        msg.appointment_id
        and msg.appointment.status == "confirmed"
        and msg.appointment.revision == msg.revision
        and msg.appointment.start > timezone.now()
    )


def deliver(msg):
    if msg.channel == "preview" or msg.organisation.is_demo:
        return "preview", ""
    if msg.channel == "email":
        if not settings.EMAIL_HOST or not msg.patient.email:
            raise Unconfigured("SMTP or patient email is not configured.")
        try:
            send_mail(
                "Appointment update",
                msg.body,
                settings.DEFAULT_FROM_EMAIL,
                [msg.patient.email],
                fail_silently=False,
            )
        except Exception as exc:
            raise Uncertain(
                "SMTP acknowledgement unavailable; verify delivery before retrying."
            ) from exc
        return "accepted", ""
    if msg.channel == "whatsapp":
        if (
            not all(
                [
                    settings.WHATSAPP_TOKEN,
                    settings.WHATSAPP_PHONE_ID,
                    settings.WHATSAPP_TEMPLATE,
                    msg.patient.phone,
                ]
            )
            or settings.WHATSAPP_ORG_SLUG != msg.organisation.slug
        ):
            raise Unconfigured(
                "WhatsApp provider/template is not configured for this clinic."
            )
        payload = {
            "messaging_product": "whatsapp",
            "to": msg.patient.phone.lstrip("+"),
            "type": "template",
            "template": {
                "name": settings.WHATSAPP_TEMPLATE,
                "language": {"code": settings.WHATSAPP_LANGUAGE},
                "components": [
                    {"type": "body", "parameters": [{"type": "text", "text": msg.body}]}
                ],
            },
        }
        try:
            r = requests.post(
                f"https://graph.facebook.com/{settings.WHATSAPP_GRAPH_VERSION}/{settings.WHATSAPP_PHONE_ID}/messages",
                headers={"Authorization": "Bearer " + settings.WHATSAPP_TOKEN},
                json=payload,
                timeout=15,
            )
        except requests.RequestException as exc:
            raise Uncertain(
                "Provider response missing. Verify before resending."
            ) from exc
        if r.status_code == 429:
            return "retry", ""
        if r.status_code >= 500:
            raise Uncertain("Provider server error; acceptance is uncertain.")
        if r.status_code >= 400:
            raise Unconfigured(
                "Provider rejected the message. Check credentials and approved template."
            )
        data = r.json()
        reference = data.get("messages", [{}])[0].get("id", "")
        if not reference:
            raise Uncertain("Provider did not return a message reference.")
        return "accepted", reference
    raise Unconfigured("Channel unavailable.")


def quiet_due(org, tzname):
    local = timezone.now().astimezone(ZoneInfo(tzname))
    quiet = (
        (local.hour >= org.quiet_start or local.hour < org.quiet_end)
        if org.quiet_start > org.quiet_end
        else org.quiet_start <= local.hour < org.quiet_end
    )
    if not quiet:
        return local
    target = local.replace(hour=org.quiet_end, minute=0, second=0, microsecond=0)
    return target + timedelta(days=1) if target <= local else target


@transaction.atomic
def prepare_recalls():
    queued = M.Outbox.objects.filter(
        recall_id=OuterRef("pk"),
        created_at__gte=OuterRef("approved_at"),
        purpose="recall",
    )
    candidates = (
        M.Recall.objects.select_for_update(skip_locked=True)
        .filter(
            status__in=["approved", "due"],
            approved_at__isnull=False,
            patient__recall_consent=True,
            organisation__status="active",
            due__lte=timezone.now().date() + timedelta(days=1),
        )
        .annotate(already_queued=Exists(queued))
        .filter(already_queued=False)
        .order_by("due", "pk")
    )
    for r in candidates.select_related("organisation", "patient", "branch")[:500]:
        localdate = timezone.now().astimezone(ZoneInfo(r.branch.timezone)).date()
        if r.due > localdate:
            continue
        r.status = "due"
        r.save()
        if not r.patient.recall_consent:
            continue
        M.Outbox.objects.get_or_create(
            organisation=r.organisation,
            key=f"recall:{r.pk}:{r.approved_at.isoformat()}",
            defaults={
                "patient": r.patient,
                "recall": r,
                "purpose": "recall",
                "channel": r.patient.channel,
                "due": quiet_due(r.organisation, r.branch.timezone),
                "body": f"{r.organisation.name}: your clinic has requested a follow-up appointment. Please contact reception to arrange a suitable time.",
            },
        )


def process_one():
    with transaction.atomic():
        # A lease that expired during a possible send is uncertain, never blindly resent.
        M.Outbox.objects.filter(
            status="processing", lease_at__lt=timezone.now() - timedelta(minutes=5)
        ).update(
            status="uncertain",
            error="Worker lease expired; delivery may have occurred. Verify manually.",
        )
        msg = (
            M.Outbox.objects.select_for_update(skip_locked=True)
            .filter(
                status__in=["pending", "retry"], due__lte=timezone.now(), attempts__lt=5
            )
            .order_by("due", "pk")
            .first()
        )
        if not msg:
            return False
        if not valid_message(msg):
            msg.status = "cancelled"
            msg.error = "Consent, schedule or account changed"
            msg.save()
            return True
        msg.status = "processing"
        msg.lease_at = timezone.now()
        msg.lease_token = uuid.uuid4()
        msg.attempts += 1
        msg.save()
        token = msg.lease_token
    msg = M.Outbox.objects.select_related(
        "patient", "organisation", "appointment", "recall"
    ).get(pk=msg.pk)
    # Minimise stale sends; a provider call already in progress cannot be withdrawn.
    state = "cancelled"
    detail = "State changed before delivery"
    reference = ""
    if valid_message(msg):
        try:
            state, reference = deliver(msg)
            detail = (
                "Local preview only - not sent"
                if state == "preview"
                else "Provider acknowledgement recorded"
            )
        except Unconfigured as exc:
            state = "unconfigured"
            detail = str(exc)
        except Uncertain as exc:
            state = "uncertain"
            detail = str(exc)
        except Exception:
            state = "uncertain"
            detail = "Unexpected delivery result; verify before retrying."
    with transaction.atomic():
        msg = M.Outbox.objects.select_for_update().get(pk=msg.pk)
        if msg.lease_token != token:
            return True
        msg.status = state
        msg.provider_id = reference
        msg.error = detail
        if state == "retry":
            if msg.attempts >= 5:
                msg.status = "failed"
            else:
                msg.due = timezone.now() + timedelta(minutes=2**msg.attempts)
        msg.save()
        M.DeliveryAttempt.objects.create(
            organisation=msg.organisation, message=msg, state=msg.status, detail=detail
        )
    return True


def cycle():
    prepare_recalls()
    count = 0
    while count < 100 and process_one():
        count += 1
    M.WorkerState.objects.update_or_create(
        name="notifications", defaults={"last_seen": timezone.now()}
    )
    return count
