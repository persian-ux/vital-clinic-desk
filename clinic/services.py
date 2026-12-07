import hashlib, json, secrets, uuid
from datetime import timedelta, datetime, time
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction, OperationalError
from django.db.models import Q
from django.utils import timezone
from . import models as M
from .access import require, scope, branches
from .request_context import request_id

BLOCKING = ["confirmed", "checked_in", "in_consultation", "completed"]
PENDING = ["pending", "retry"]


def audit(m, obj, action, reason="", actor=None):
    return M.Audit.objects.create(
        organisation=obj.organisation,
        actor=m.user if m else actor,
        action=action,
        object_type=obj.__class__.__name__,
        object_id=str(obj.pk),
        reason=reason[:250],
        request_id=request_id.get(),
    )


def check_owned(org, *objs):
    for obj in objs:
        if obj and obj.organisation_id != org.pk:
            raise ValidationError("Related records must belong to the same clinic.")


def local_instant(value, tzname):
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except (TypeError, ValueError):
            raise ValidationError("Enter a valid appointment date and time.")
    if not isinstance(value, datetime):
        raise ValidationError("Enter a valid date and time.")
    if timezone.is_aware(value):
        return value
    tz = ZoneInfo(tzname)
    candidates = []
    for fold in (0, 1):
        aware = value.replace(tzinfo=tz, fold=fold)
        if (
            aware.astimezone(ZoneInfo("UTC")).astimezone(tz).replace(tzinfo=None)
            == value
        ):
            candidates.append(aware)
    if not candidates:
        raise ValidationError("This local time does not exist due to daylight saving.")
    if len(candidates) == 2 and candidates[0].utcoffset() != candidates[1].utcoffset():
        raise ValidationError(
            "Ambiguous daylight-saving time. Select an unambiguous time."
        )
    return candidates[0]


def _key(org, key, data):
    if not key or len(key) > 90:
        raise ValidationError("A valid request key is required.")
    fp = hashlib.sha256(
        json.dumps(data, sort_keys=True, default=str).encode()
    ).hexdigest()
    obj, created = M.ActionKey.objects.get_or_create(
        organisation=org, key=key, defaults={"fingerprint": fp}
    )
    if obj.fingerprint != fp:
        raise ValidationError("That request key was used for different details.")
    return obj


def new_patient(m, data, org=None, public=False):
    org = org or m.organisation
    if not public:
        require(m, "patients", True)
        if org.pk != m.organisation_id:
            raise PermissionDenied("Patient must belong to your clinic.")
    patient = M.Patient(
        organisation=org,
        created_by=m.user if m else None,
        number="P-" + uuid.uuid4().hex[:12].upper(),
        **data,
    )
    patient.full_clean()
    patient.save()
    for purpose in ["appointment", "recall"]:
        M.Consent.objects.create(
            organisation=org,
            patient=patient,
            purpose=purpose,
            channel=patient.channel,
            allowed=getattr(patient, purpose + "_consent"),
            source="Public request" if public else "Staff entry",
            actor=m.user if m else None,
        )
    audit(m, patient, "patient.create")
    return patient


def valid_slot(
    org, doctor, branch, service, start, room=None, exclude=None, snapshot=None
):
    check_owned(org, doctor, branch, service, room)
    if not all([doctor.active, branch.active, service.active]):
        raise ValidationError("Selected service or clinician is inactive.")
    if (
        not doctor.branches.filter(pk=branch.pk).exists()
        or not doctor.services.filter(pk=service.pk).exists()
    ):
        raise ValidationError("This doctor does not offer this service at that branch.")
    if room and (not room.active or room.branch_id != branch.id):
        raise ValidationError("Invalid room for this branch.")
    now = timezone.now()
    if start < now + timedelta(minutes=org.minimum_notice):
        raise ValidationError(
            "Appointment is inside the minimum booking notice period."
        )
    if start > now + timedelta(days=org.booking_horizon):
        raise ValidationError("Appointment exceeds the booking horizon.")
    timing = snapshot or service
    if timing.duration <= 0 or timing.duration > 1440:
        raise ValidationError("Service duration must be from 1 to 1440 minutes.")
    end = start + timedelta(minutes=timing.duration)
    bs = start - timedelta(minutes=timing.buffer_before)
    be = end + timedelta(minutes=timing.buffer_after)
    local = bs.astimezone(ZoneInfo(branch.timezone))
    localend = be.astimezone(ZoneInfo(branch.timezone))
    if local.date() != localend.date():
        raise ValidationError("This booking crosses the branch working date.")
    hours = (
        M.WorkingHours.objects.filter(
            organisation=org,
            doctor=doctor,
            branch=branch,
            weekday=local.weekday(),
            start__lte=local.time().replace(tzinfo=None),
            end__gte=localend.time().replace(tzinfo=None),
        )
        .filter(Q(effective_from__isnull=True) | Q(effective_from__lte=local.date()))
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=local.date()))
    )
    if not hours.exists():
        raise ValidationError(
            "Time is outside the doctor’s available working hours, including buffers."
        )
    leaves = M.Unavailability.objects.filter(
        organisation=org, start__lt=be, end__gt=bs
    ).filter(Q(doctor=doctor) | Q(doctor__isnull=True, branch=branch))
    if leaves.exists():
        raise ValidationError("The doctor or branch is unavailable at that time.")
    clash = M.Appointment.objects.filter(
        organisation=org, status__in=BLOCKING, blocked_start__lt=be, blocked_end__gt=bs
    )
    resources = Q(doctor=doctor)
    if room:
        resources |= Q(room=room)
    if clash.filter(resources).exclude(pk=exclude).exists():
        raise ValidationError(
            "That appointment time has just been taken. Choose another slot."
        )
    return end, bs, be


def retry_database(fn):
    import functools, time as clock

    @functools.wraps(fn)
    def wrapped(*args, **kwargs):
        for attempt in range(3):
            try:
                return fn(*args, **kwargs)
            except OperationalError as exc:
                if exc.args[0] not in (1205, 1213) or attempt == 2:
                    raise
                clock.sleep(0.03 * (attempt + 1))

    return wrapped


@retry_database
@transaction.atomic
def book(m, patient, doctor, branch, service, start, key, room=None, public=False):
    org = M.Organisation.objects.select_for_update().get(pk=patient.organisation_id)
    if not org.writable:
        raise PermissionDenied("Clinic is not accepting changes.")
    if public:
        if m is not None or not org.public_booking:
            raise PermissionDenied()
    else:
        require(m, "appointments", True, branch, doctor)
    check_owned(org, patient, doctor, branch, service, room)
    if not public and (
        m.organisation_id != org.pk
        or not scope(m, M.Patient).filter(pk=patient.pk).exists()
    ):
        raise PermissionDenied("Patient is outside your access.")
    if not patient.active:
        raise ValidationError("This patient is archived.")
    action = _key(
        org,
        key,
        {
            "patient": patient.pk,
            "doctor": doctor.pk,
            "branch": branch.pk,
            "service": service.pk,
            "room": room.pk if room else None,
            "start": start,
            "public": public,
        },
    )
    if action.result_id:
        return M.Appointment.objects.get(pk=action.result_id, organisation=org)
    doctor = M.Doctor.objects.select_for_update().get(pk=doctor.pk, organisation=org)
    if room:
        room = M.Room.objects.select_for_update().get(pk=room.pk, organisation=org)
    end, bs, be = valid_slot(org, doctor, branch, service, start, room)
    a = M.Appointment.objects.create(
        organisation=org,
        patient=patient,
        doctor=doctor,
        branch=branch,
        service=service,
        room=room,
        start=start,
        end=end,
        blocked_start=bs,
        blocked_end=be,
        fee=service.fee,
        duration=service.duration,
        buffer_before=service.buffer_before,
        buffer_after=service.buffer_after,
        service_name=service.name,
        status="requested" if public else "confirmed",
        source="public" if public else "staff",
    )
    action.result_id = a.pk
    action.save()
    event(m, a, "requested" if public else "booked")
    if not public:
        reminders(a)
    return a


def event(m, a, action, detail=""):
    M.AppointmentEvent.objects.create(
        organisation=a.organisation,
        appointment=a,
        actor=m.user if m else None,
        action=action,
        detail=detail[:300],
    )
    audit(m, a, "appointment." + action, detail)


def _message(a, kind):
    dt = a.start.astimezone(ZoneInfo(a.branch.timezone))
    return f"{a.organisation.name}: appointment {kind} for {dt:%d %b %Y at %H:%M} ({a.branch.timezone}), {a.branch.name}. Please contact the clinic for changes."


def reminders(a):
    if a.status != "confirmed":
        return
    now = timezone.now()
    offsets = a.organisation.reminders or [1440, 120]
    entries = [("confirmation", now)] + [
        (str(int(o)), a.start - timedelta(minutes=int(o)))
        for o in offsets
        if 0 < int(o) <= 10080
    ]
    for name, due in entries:
        if name != "confirmation":
            if due <= now:
                continue
            local = due.astimezone(ZoneInfo(a.branch.timezone))
            org = a.organisation
            quiet = (
                (local.hour >= org.quiet_start or local.hour < org.quiet_end)
                if org.quiet_start > org.quiet_end
                else org.quiet_start <= local.hour < org.quiet_end
            )
            if quiet:
                target = local.replace(
                    hour=org.quiet_end, minute=0, second=0, microsecond=0
                )
                if target <= local:
                    target += timedelta(days=1)
                due = target
            if due >= a.start:
                continue
        M.Outbox.objects.get_or_create(
            organisation=a.organisation,
            key=f"appointment:{a.pk}:{a.revision}:{name}",
            defaults={
                "patient": a.patient,
                "appointment": a,
                "revision": a.revision,
                "channel": a.patient.channel,
                "body": _message(
                    a, "confirmed" if name == "confirmation" else "reminder"
                ),
                "due": due,
            },
        )


@retry_database
@transaction.atomic
def reschedule(m, a, start, doctor, branch, room, key, revision):
    org = M.Organisation.objects.select_for_update().get(pk=a.organisation_id)
    require(m, "appointments", True, a.branch, a.doctor)
    require(m, "appointments", True, branch, doctor)
    check_owned(org, doctor, branch, room)
    action = _key(
        org,
        key,
        {
            "appointment": a.pk,
            "start": start,
            "doctor": doctor.pk,
            "branch": branch.pk,
            "room": room.pk if room else None,
            "revision": revision,
        },
    )
    if action.result_id:
        return M.Appointment.objects.get(pk=a.pk, organisation=org)
    list(
        M.Doctor.objects.select_for_update()
        .filter(pk__in=sorted({a.doctor_id, doctor.pk}))
        .order_by("pk")
    )
    list(
        M.Room.objects.select_for_update()
        .filter(pk__in=sorted({x for x in [a.room_id, room.pk if room else None] if x}))
        .order_by("pk")
    )
    a = M.Appointment.objects.select_for_update().get(pk=a.pk, organisation=org)
    if a.revision != revision:
        raise ValidationError("This appointment changed. Reload before editing.")
    if a.status not in ["confirmed", "requested"]:
        raise ValidationError("Only requested or confirmed visits may be rescheduled.")
    end, bs, be = valid_slot(
        org, doctor, branch, a.service, start, room, exclude=a.pk, snapshot=a
    )
    old = a.start.isoformat()
    a.start = start
    a.end = end
    a.blocked_start = bs
    a.blocked_end = be
    a.doctor = doctor
    a.branch = branch
    a.room = room
    a.revision += 1
    a.save()
    M.Outbox.objects.filter(appointment=a, status__in=PENDING).update(
        status="cancelled", error="Schedule changed"
    )
    reminders(a)
    event(m, a, "rescheduled", f"Previous start {old}")
    action.result_id = a.pk
    action.save()
    return a


TRANSITIONS = {
    "requested": ["confirmed", "cancelled"],
    "confirmed": ["checked_in", "cancelled", "no_show"],
    "checked_in": ["in_consultation", "cancelled"],
    "in_consultation": ["completed"],
    "completed": [],
    "cancelled": [],
    "no_show": [],
}


@retry_database
@transaction.atomic
def transition(m, a, status, reason="", revision=None):
    org = M.Organisation.objects.select_for_update().get(pk=a.organisation_id)
    require(m, "appointments", True, a.branch, a.doctor)
    M.Doctor.objects.select_for_update().get(pk=a.doctor_id)
    if a.room_id:
        M.Room.objects.select_for_update().get(pk=a.room_id)
    a = M.Appointment.objects.select_for_update().get(pk=a.pk, organisation=org)
    if revision is not None and a.revision != revision:
        raise ValidationError("Appointment changed. Reload this page.")
    if status == a.status:
        return a
    if status not in TRANSITIONS.get(a.status, []):
        raise ValidationError("That status transition is not allowed.")
    if status in ["in_consultation", "completed"] and m.role not in [
        "owner",
        "doctor",
        "nurse",
    ]:
        raise PermissionDenied("Only clinical staff can start/complete a consultation.")
    if status in ["cancelled", "no_show"] and not reason.strip():
        raise ValidationError("A reason is required.")
    if status == "confirmed":
        end, bs, be = valid_slot(
            org,
            a.doctor,
            a.branch,
            a.service,
            a.start,
            a.room,
            exclude=a.pk,
            snapshot=a,
        )
        a.end = end
        a.blocked_start = bs
        a.blocked_end = be
    if status == "no_show" and timezone.now() < a.start + timedelta(
        minutes=org.no_show_grace
    ):
        raise ValidationError("The no-show grace period has not elapsed.")
    if status in [
        "checked_in",
        "in_consultation",
        "completed",
    ] and timezone.now() < a.start - timedelta(minutes=30):
        raise ValidationError("The appointment is too far in the future.")
    a.status = status
    a.reason = reason[:250]
    a.revision += 1
    if status == "checked_in":
        a.checked_in_at = timezone.now()
    if status == "completed":
        a.completed_at = timezone.now()
    a.save()
    M.Outbox.objects.filter(appointment=a, status__in=PENDING).update(
        status="cancelled", error="Appointment state changed"
    )
    reminders(a)
    event(m, a, status, reason)
    return a


@transaction.atomic
def save_schedule(m, obj):
    require(m, "settings", True)
    check_owned(m.organisation, obj, obj.doctor, obj.branch)
    M.Organisation.objects.select_for_update().get(pk=m.organisation_id)
    if isinstance(obj, M.WorkingHours):
        M.Doctor.objects.select_for_update().get(pk=obj.doctor_id)
        if M.Appointment.objects.filter(
            doctor=obj.doctor,
            branch=obj.branch,
            status__in=BLOCKING,
            start__gte=timezone.now(),
        ).exists():
            raise ValidationError(
                "Resolve future appointments for this doctor/branch before changing working hours."
            )
    else:
        docs = M.Doctor.objects.filter(organisation=m.organisation)
        docs = (
            docs.filter(pk=obj.doctor_id)
            if obj.doctor_id
            else docs.filter(branches=obj.branch)
        )
        list(docs.select_for_update().order_by("pk"))
        conflicts = M.Appointment.objects.filter(
            organisation=m.organisation,
            status__in=BLOCKING,
            blocked_start__lt=obj.end,
            blocked_end__gt=obj.start,
        )
        conflicts = (
            conflicts.filter(doctor=obj.doctor)
            if obj.doctor_id
            else conflicts.filter(branch=obj.branch)
        )
        if conflicts.exists():
            raise ValidationError(
                "Confirmed visits overlap this closure. Reschedule or cancel them first."
            )
    obj.full_clean()
    obj.save()
    audit(m, obj, "availability.save")


RECALL_TRANSITIONS = {
    "draft": ["approved", "cancelled"],
    "approved": ["contacted", "booked", "paused", "cancelled"],
    "due": ["contacted", "booked", "paused", "cancelled"],
    "contacted": ["contacted", "booked", "paused", "cancelled"],
    "booked": ["completed", "paused", "cancelled"],
    "paused": ["approved", "cancelled"],
    "completed": [],
    "cancelled": [],
}


@transaction.atomic
def recall_action(m, r, status, appointment=None, outcome=""):
    require(m, "recalls", True, r.branch, r.doctor)
    r = M.Recall.objects.select_for_update().get(pk=r.pk, organisation=m.organisation)
    allowed = RECALL_TRANSITIONS
    if status not in allowed.get(r.status, []):
        raise ValidationError("Invalid recall transition.")
    if status == "approved":
        require(m, "clinical", True, r.branch, r.doctor)
        r.approved_by = m.user
        r.approved_at = timezone.now()
    if status == "booked":
        if (
            not appointment
            or appointment.patient_id != r.patient_id
            or appointment.status not in BLOCKING
            or not scope(m, M.Appointment).filter(pk=appointment.pk).exists()
        ):
            raise ValidationError(
                "Choose a confirmed appointment for this patient within your access."
            )
        r.appointment = appointment
    if status == "completed" and (
        not r.appointment_id or r.appointment.status != "completed"
    ):
        raise ValidationError("Complete the linked visit first.")
    if status == "contacted":
        r.contact_count += 1
    r.status = status
    r.outcome = outcome[:250]
    r.owner = m.user
    r.save()
    if status in ["paused", "cancelled", "booked", "completed"]:
        M.Outbox.objects.filter(recall=r, status__in=PENDING).update(status="cancelled")
    audit(m, r, "recall." + status, outcome)
    return r


@transaction.atomic
def issue_invoice(m, a, discount=Decimal("0"), tax_rate=Decimal("0")):
    require(m, "billing", True, a.branch)
    M.Organisation.objects.select_for_update().get(pk=m.organisation_id)
    if a.status in ["requested", "cancelled", "no_show"]:
        raise ValidationError("Invoice a confirmed or attended visit.")
    if discount < 0 or discount > a.fee or not 0 <= tax_rate <= 100:
        raise ValidationError("Invalid discount or tax rate.")
    existing = M.Invoice.objects.filter(
        organisation=m.organisation, appointment=a
    ).first()
    if existing:
        return existing
    total = ((a.fee - discount) * (1 + tax_rate / 100)).quantize(
        Decimal(".01"), rounding=ROUND_HALF_UP
    )
    obj = M.Invoice.objects.create(
        organisation=m.organisation,
        patient=a.patient,
        appointment=a,
        number=f"VC-{m.organisation_id}-{a.pk:06}",
        description=a.service_name or a.service.name,
        subtotal=a.fee,
        discount=discount,
        tax_rate=tax_rate,
        total=total,
    )
    M.InvoiceLine.objects.create(
        organisation=m.organisation,
        invoice=obj,
        description=obj.description,
        unit_price=a.fee,
    )
    audit(m, obj, "invoice.issue")
    return obj


@transaction.atomic
def payment(m, invoice, amount, kind, method, reference, reason, key):
    require(m, "billing", True, invoice.appointment.branch)
    invoice = M.Invoice.objects.select_for_update().get(
        pk=invoice.pk, organisation=m.organisation
    )
    if kind not in ["payment", "credit", "refund"] or amount <= 0:
        raise ValidationError("Invalid payment entry.")
    existing = M.Payment.objects.filter(organisation=m.organisation, key=key).first()
    if existing:
        if (
            existing.invoice_id,
            existing.amount,
            existing.kind,
            existing.method,
            existing.reference,
            existing.reason,
        ) != (invoice.pk, amount, kind, method, reference, reason):
            raise ValidationError("Request key conflicts with an existing entry.")
        return existing
    if kind == "payment" and amount > invoice.balance:
        raise ValidationError("Amount exceeds the outstanding balance.")
    if kind == "credit" and amount > invoice.total - invoice.credited:
        raise ValidationError("Credit exceeds remaining invoice value.")
    if kind == "refund" and amount > min(
        invoice.paid - invoice.refunded, max(Decimal("0"), -invoice.balance)
    ):
        raise ValidationError(
            "Record an authorised credit before refunding the resulting overpayment."
        )
    if kind in ["credit", "refund"] and not reason:
        raise ValidationError("A reason is required.")
    obj = M.Payment.objects.create(
        organisation=m.organisation,
        invoice=invoice,
        amount=amount,
        kind=kind,
        method=method,
        reference=reference,
        reason=reason,
        actor=m.user,
        key=key,
    )
    audit(m, obj, "billing." + kind, reason)
    return obj


def slots(org, doctor, branch, service, date, room=None):
    if date < timezone.now().astimezone(
        ZoneInfo(branch.timezone)
    ).date() or date > timezone.now().astimezone(
        ZoneInfo(branch.timezone)
    ).date() + timedelta(days=org.booking_horizon):
        return []
    answers = []
    for h in M.WorkingHours.objects.filter(
        organisation=org, doctor=doctor, branch=branch, weekday=date.weekday()
    ):
        current = datetime.combine(date, h.start) + timedelta(
            minutes=service.buffer_before
        )
        stop = datetime.combine(date, h.end)
        while current < stop and len(answers) < 96:
            try:
                instant = local_instant(current, branch.timezone)
                valid_slot(org, doctor, branch, service, instant, room)
                answers.append(
                    {"value": instant.isoformat(), "label": instant.strftime("%H:%M")}
                )
            except ValidationError:
                pass
            current += timedelta(minutes=max(5, min(org.slot_increment, 60)))
    return list({a["value"]: a for a in answers}.values())[:96]
