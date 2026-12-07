import base64, csv, hashlib, hmac, io, json, secrets, uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import wraps
from zoneinfo import ZoneInfo
import pyotp, qrcode
from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError, PermissionDenied, BadRequest
from django.db import transaction
from django.db.models import Count, Sum, Q
from django.http import (
    JsonResponse,
    HttpResponse,
    HttpResponseBadRequest,
    Http404,
    FileResponse,
)
from django.shortcuts import redirect, get_object_or_404
from .presentation import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST, require_http_methods
from django.views.decorators.csrf import csrf_exempt
from . import models as M, forms as F, services as S
from .access import can, require, scope, branches
from .security import throttle, encrypt, verify_mfa, mark_mfa_verified


def positive_id(value):
    if not str(value).isascii() or not str(value).isdigit() or not 0 < len(str(value)) <= 18 or int(value) <= 0:
        raise BadRequest("Invalid record identifier.")
    return int(value)


def area(cap=None, write=False):
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapped(request, *a, **kw):
            m = request.membership
            if not m:
                if request.user.is_superuser:
                    return redirect("/platform/")
                raise PermissionDenied(
                    "No active clinic membership. Ask your administrator."
                )
            if cap:
                require(m, cap, write)
            return fn(request, *a, **kw)

        return wrapped

    return decorator


def error(form, exc):
    form.add_error(
        None, "; ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc)
    )


def paged(request, rows):
    from django.core.paginator import Paginator

    return Paginator(rows, 25).get_page(request.GET.get("page"))


def table(request, title, headers, rows, new=None, tabs=None, subtitle=""):
    search = request.GET.get("q", "").strip().casefold()[:100]
    if search:
        rows = [
            row
            for row in rows
            if any(search in str(cell).casefold() for cell in row["cells"])
        ]
    return render(
        request,
        "table.html",
        {
            "title": title,
            "headers": headers,
            "page": paged(request, rows),
            "new_url": new,
            "tabs": tabs or [],
            "subtitle": subtitle,
        },
    )


def form_page(request, form, title, back="/", extra=None):
    return render(
        request,
        "form.html",
        {"form": form, "title": title, "back": back, **(extra or {})},
    )


def audit_read(m, obj):
    S.audit(m, obj, "record.view")


def dt(value):
    return timezone.localtime(value).strftime("%d %b %Y · %H:%M") if value else "—"


def filtered(request, q):
    branch = request.GET.get("branch")
    if branch and branch.isdigit():
        q = q.filter(branch_id=int(branch))
    status = request.GET.get("status")
    if status and status in dict(M.STATUSES):
        q = q.filter(status=status)
    for name, lookup in [("from", "start__gte"), ("to", "start__lt")]:
        if request.GET.get(name):
            try:
                day = date.fromisoformat(request.GET[name]) + (
                    timedelta(days=1) if name == "to" else timedelta()
                )
                q = q.filter(
                    **{
                        lookup: S.local_instant(
                            datetime.combine(day, datetime.min.time()),
                            request.membership.organisation.timezone,
                        )
                    }
                )
            except ValueError:
                pass
    return q


@require_http_methods(["GET", "POST"])
def sign_in(request):
    if request.user.is_authenticated:
        return redirect("/")
    problem = ""
    limited = False
    if request.method == "POST":
        username = request.POST.get("username", "")[:150]
        ip = request.META.get("REMOTE_ADDR", "")
        if not throttle("login-ip:" + ip, 50, 900) or not throttle(
            "login-user:" + username.casefold(), 12, 900
        ):
            problem = "Too many attempts. Please try again later."
            limited = True
        else:
            user = authenticate(
                request, username=username, password=request.POST.get("password", "")
            )
            if user:
                if (
                    M.SecurityProfile.objects.filter(user=user)
                    .exclude(secret="")
                    .exists()
                ):
                    request.session.cycle_key()
                    request.session["mfa_user"] = user.pk
                    request.session["mfa_at"] = timezone.now().timestamp()
                    return redirect("/mfa/")
                login(request, user)
                return redirect("/")
            problem = "The sign-in details could not be verified."
    response = render(request, "login.html", {"problem": problem, "title": "Welcome back"}, status=429 if limited else 200)
    if limited:
        response["Retry-After"] = "900"
    return response


@require_POST
def sign_out(request):
    logout(request)
    return redirect("/login/")


@require_http_methods(["GET", "POST"])
def mfa_login(request):
    user_id = request.session.get("mfa_user")
    if (
        not user_id
        or timezone.now().timestamp() - request.session.get("mfa_at", 0) > 300
    ):
        return redirect("/login/")
    problem = ""
    if request.method == "POST":
        user = get_object_or_404(get_user_model(), pk=user_id, is_active=True)
        if throttle("mfa:" + str(user_id), 8, 300) and verify_mfa(
            user, request.POST.get("code", "")
        ):
            del request.session["mfa_user"]
            request.session.pop("mfa_at", None)
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            mark_mfa_verified(request, user)
            return redirect("/")
        problem = (
            "Code could not be verified. Check your authenticator or recovery code."
        )
    return render(request, "mfa.html", {"problem": problem})


@login_required
@require_http_methods(["GET", "POST"])
def security(request):
    profile, _ = M.SecurityProfile.objects.get_or_create(user=request.user)
    codes = []
    qr = ""
    secret = ""
    if request.method == "POST":
        if not throttle(
            "security:" + str(request.user.pk), 8, 300
        ) or not request.user.check_password(request.POST.get("password", "")):
            messages.error(request, "Password verification failed.")
        elif request.POST.get("action") == "enrol" and not profile.secret:
            secret = request.session.get("enrol_secret", "")
            if secret and timezone.now().timestamp() - request.session.get("enrol_at", 0) <= 600:
                with transaction.atomic():
                    profile = M.SecurityProfile.objects.select_for_update().get(pk=profile.pk)
                    if profile.secret:
                        messages.error(request, "Authenticator is already enabled. Sign in again.")
                    else:
                        profile.secret = encrypt(secret)
                        profile.save(update_fields=["secret"])
                        if verify_mfa(request.user, request.POST.get("code", "")):
                            profile.refresh_from_db()
                            codes = [secrets.token_hex(8) for _ in range(8)]
                            profile.recovery = [make_password(c) for c in codes]
                            profile.save(update_fields=["recovery"])
                            request.session.pop("enrol_secret", None)
                            request.session.pop("enrol_at", None)
                            request.session.cycle_key()
                            mark_mfa_verified(request, request.user)
                            messages.success(request, "Authenticator enabled. Store your recovery codes safely.")
                        else:
                            transaction.set_rollback(True)
                            profile.secret = ""
                            messages.error(request, "Authenticator code was not accepted.")
            else:
                request.session.pop("enrol_secret", None)
                messages.error(request, "Setup expired. Scan the new code and try again.")
    if not profile.secret:
        if timezone.now().timestamp() - request.session.get("enrol_at", 0) > 600:
            request.session.pop("enrol_secret", None)
        if "enrol_secret" not in request.session:
            request.session["enrol_secret"] = pyotp.random_base32()
            request.session["enrol_at"] = timezone.now().timestamp()
        secret = request.session["enrol_secret"]
        request.session.modified = True
        image = qrcode.make(
            pyotp.TOTP(secret).provisioning_uri(
                request.user.username, issuer_name="Vital ClinicDesk"
            )
        )
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        qr = base64.b64encode(buf.getvalue()).decode()
    return render(
        request,
        "security.html",
        {
            "title": "Account security",
            "profile": profile,
            "qr": qr,
            "secret": secret,
            "codes": codes,
        },
    )


@login_required
@require_POST
def choose_clinic(request):
    membership = get_object_or_404(
        M.Membership,
        user=request.user,
        active=True,
        organisation_id=positive_id(request.POST.get("organisation")),
    )
    request.session["organisation_id"] = membership.organisation_id
    return redirect("/")


@area()
def dashboard(request):
    m = request.membership
    today = timezone.localdate()
    q = scope(m, M.Appointment).select_related("patient", "doctor", "service", "branch")
    start = S.local_instant(
        datetime.combine(today, datetime.min.time()), m.organisation.timezone
    )
    end = start + timedelta(days=1)
    visits = q.filter(start__gte=start, start__lt=end)
    counts = {
        x["status"]: x["n"] for x in visits.values("status").annotate(n=Count("id"))
    }
    upcoming = (
        q.filter(
            start__gte=timezone.now(), status__in=["confirmed", "requested"]
        ).order_by("start")[:6]
        if can(m, "appointments")
        else q.none()
    )
    recalls = (
        scope(m, M.Recall)
        .filter(due__lte=today, status__in=["approved", "due", "contacted"])
        .count()
        if can(m, "recalls")
        else None
    )
    worker = M.WorkerState.objects.filter(name="notifications").first()
    worker_ok = worker and timezone.now() - worker.last_seen < timedelta(minutes=3)
    return render(
        request,
        "dashboard.html",
        {
            "title": "Clinic overview",
            "today": today,
            "visits": visits.count(),
            "waiting": counts.get("checked_in", 0),
            "completed": counts.get("completed", 0),
            "recall_count": recalls,
            "upcoming": upcoming,
            "requests": q.filter(status="requested").count(),
            "counts": counts,
            "worker_ok": worker_ok,
            "reminder_issues": scope(m, M.Outbox)
            .filter(status__in=["failed", "unconfigured", "uncertain"])
            .count()
            if can(m, "communications")
            else None,
        },
    )


@area("appointments")
def appointments(request):
    q = (
        filtered(request, scope(request.membership, M.Appointment))
        .select_related("patient", "doctor", "branch", "service")
        .order_by("-start")
    )
    search = request.GET.get("q", "")[:100]
    if search:
        q = q.filter(
            Q(patient__name__icontains=search) | Q(patient__number__icontains=search)
        )
    return render(
        request,
        "appointments.html",
        {"title": "Appointments", "page": paged(request, q), "statuses": M.STATUSES},
    )


@area("appointments")
def calendar(request):
    try:
        day = date.fromisoformat(request.GET.get("date", ""))
    except ValueError:
        day = timezone.localdate()
    start = S.local_instant(
        datetime.combine(day, datetime.min.time()),
        request.membership.organisation.timezone,
    )
    span = 7 if request.GET.get("view") == "week" else 1
    q = (
        scope(request.membership, M.Appointment)
        .filter(start__gte=start, start__lt=start + timedelta(days=span))
        .select_related("patient", "doctor", "service")
        .order_by("start")
    )
    if request.GET.get("doctor", "").isdigit():
        q = q.filter(doctor_id=request.GET["doctor"])
    if request.GET.get("branch", "").isdigit():
        q = q.filter(branch_id=request.GET["branch"])
    if request.GET.get("room", "").isdigit():
        q = q.filter(room_id=request.GET["room"])
    if request.GET.get("status") in dict(M.STATUSES):
        q = q.filter(status=request.GET["status"])
    days = [
        {
            "date": day + timedelta(days=i),
            "visits": [
                v
                for v in q
                if timezone.localtime(v.start).date() == day + timedelta(days=i)
            ],
        }
        for i in range(span)
    ]
    return render(
        request,
        "calendar.html",
        {
            "title": "Appointment calendar",
            "days": days,
            "day": day,
            "previous": day - timedelta(days=span),
            "next_day": day + timedelta(days=span),
            "span": span,
            "doctors": scope(request.membership, M.Doctor),
            "rooms": scope(request.membership, M.Room),
            "statuses": M.STATUSES,
        },
    )


@area("appointments", True)
@require_http_methods(["GET", "POST"])
def appointment_new(request):
    m = request.membership
    form = F.AppointmentForm(
        request.POST or None,
        member=m,
        initial={"key": uuid.uuid4().hex, "patient": request.GET.get("patient")},
    )
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            start = S.local_instant(d["start"], d["branch"].timezone)
            a = S.book(
                m,
                d["patient"],
                d["doctor"],
                d["branch"],
                d["service"],
                start,
                d["key"],
                d["room"],
            )
            messages.success(request, "Appointment confirmed.")
            return redirect("appointment_detail", pk=a.pk)
        except ValidationError as exc:
            error(form, exc)
    return form_page(
        request, form, "Book an appointment", "/appointments/", {"booking_form": True}
    )


@area("appointments")
@require_http_methods(["GET", "POST"])
def appointment_detail(request, pk):
    m = request.membership
    a = get_object_or_404(
        scope(m, M.Appointment).select_related(
            "patient", "doctor", "service", "branch", "room"
        ),
        pk=pk,
    )
    if request.method == "POST":
        try:
            S.transition(
                m,
                a,
                request.POST.get("status"),
                request.POST.get("reason", ""),
                int(request.POST.get("revision", 0)),
            )
            messages.success(request, "Appointment updated.")
            return redirect("appointment_detail", pk=pk)
        except (ValidationError, ValueError) as exc:
            messages.error(
                request,
                "; ".join(exc.messages)
                if isinstance(exc, ValidationError)
                else "Invalid revision.",
            )
    transitions = S.TRANSITIONS[a.status]
    if m.role not in ["owner", "doctor", "nurse"]:
        transitions = [
            x for x in transitions if x not in ["in_consultation", "completed"]
        ]
    note = (
        scope(m, M.Encounter).filter(appointment=a).first()
        if can(m, "clinical")
        else None
    )
    if note:
        audit_read(m, note)
    invoice = (
        M.Invoice.objects.filter(organisation=m.organisation, appointment=a).first()
        if can(m, "billing")
        else None
    )
    return render(
        request,
        "appointment_detail.html",
        {
            "title": "Appointment details",
            "a": a,
            "transitions": [(x, dict(M.STATUSES)[x]) for x in transitions],
            "events": a.events.order_by("-created_at"),
            "note": note,
            "invoice": invoice,
        },
    )


@area("appointments", True)
@require_http_methods(["GET", "POST"])
def appointment_reschedule(request, pk):
    m = request.membership
    a = get_object_or_404(scope(m, M.Appointment), pk=pk)
    form = F.AppointmentForm(
        request.POST or None,
        member=m,
        reschedule=True,
        initial={
            "branch": a.branch_id,
            "doctor": a.doctor_id,
            "room": a.room_id,
            "start": a.start.astimezone(ZoneInfo(a.branch.timezone)).strftime(
                "%Y-%m-%dT%H:%M"
            ),
            "key": uuid.uuid4().hex,
            "revision": a.revision,
        },
    )
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            S.reschedule(
                m,
                a,
                S.local_instant(d["start"], d["branch"].timezone),
                d["doctor"],
                d["branch"],
                d["room"],
                d["key"],
                d["revision"],
            )
            messages.success(
                request,
                "Visit rescheduled. Previous pending reminders have been cancelled.",
            )
            return redirect("appointment_detail", pk=pk)
        except ValidationError as exc:
            error(form, exc)
    return form_page(request, form, "Reschedule appointment", f"/appointments/{pk}/")


@area("appointments")
def slots_api(request):
    m = request.membership
    try:
        doctor = get_object_or_404(scope(m, M.Doctor), pk=request.GET.get("doctor"))
        branch = get_object_or_404(branches(m), pk=request.GET.get("branch"))
        service = get_object_or_404(scope(m, M.Service), pk=request.GET.get("service"))
        day = date.fromisoformat(request.GET.get("date", ""))
        room = (
            get_object_or_404(scope(m, M.Room), pk=request.GET["room"])
            if request.GET.get("room")
            else None
        )
        return JsonResponse(
            {"slots": S.slots(m.organisation, doctor, branch, service, day, room)}
        )
    except (ValueError, TypeError):
        return JsonResponse(
            {"error": "Choose a branch, doctor, service and date."}, status=400
        )


@area("patients")
def patients(request):
    q = scope(request.membership, M.Patient).order_by("name")
    search = request.GET.get("q", "")[:100]
    if search:
        q = q.filter(
            Q(name__icontains=search)
            | Q(phone__icontains=search)
            | Q(number__icontains=search)
        )
    rows = [
        {
            "cells": [
                p.name,
                p.number,
                p.phone or "—",
                p.get_language_display(),
                "Active" if p.active else "Archived",
            ],
            "url": f"/patients/{p.pk}/",
        }
        for p in q[:2000]
    ]
    return table(
        request,
        "Patients",
        ["Patient", "Record number", "Phone", "Language", "Status"],
        rows,
        "/patients/new/",
        subtitle="Patient demographics are shared within your clinic. Clinical notes have separate permissions.",
    )


@area("patients", True)
@require_http_methods(["GET", "POST"])
def patient_edit(request, pk=None):
    m = request.membership
    p = get_object_or_404(scope(m, M.Patient), pk=pk) if pk else None
    form = F.PatientForm(request.POST or None, instance=p)
    form.instance.organisation = m.organisation
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            if p:
                original = M.Patient.objects.select_for_update().get(
                    pk=p.pk, organisation=m.organisation
                )
                old = {
                    k: getattr(original, k + "_consent")
                    for k in ["appointment", "recall"]
                }
                old_channel = original.channel
                obj = form.save()
                for k, v in old.items():
                    if old_channel != obj.channel:
                        M.Consent.objects.create(
                            organisation=m.organisation,
                            patient=obj,
                            purpose=k,
                            channel=old_channel,
                            allowed=False,
                            source="Contact channel changed",
                            actor=m.user,
                        )
                    if getattr(obj, k + "_consent") != v or old_channel != obj.channel:
                        M.Consent.objects.create(
                            organisation=m.organisation,
                            patient=obj,
                            purpose=k,
                            channel=obj.channel,
                            allowed=getattr(obj, k + "_consent"),
                            source="Staff update",
                            actor=m.user,
                        )
                S.audit(m, obj, "patient.update")
            else:
                obj = S.new_patient(m, form.cleaned_data)
        messages.success(request, "Patient record saved.")
        return redirect("patient_detail", pk=obj.pk)
    return form_page(
        request, form, "Edit patient" if p else "Add patient", "/patients/"
    )


@area("patients")
def patient_detail(request, pk):
    m = request.membership
    p = get_object_or_404(scope(m, M.Patient), pk=pk)
    audit_read(m, p)
    appts = (
        scope(m, M.Appointment)
        .filter(patient=p)
        .select_related("doctor", "service")
        .order_by("-start")[:50]
    )
    notes = (
        scope(m, M.Encounter)
        .filter(appointment__patient=p)
        .select_related("author", "appointment")
        if can(m, "clinical")
        else []
    )
    files = scope(m, M.Attachment).filter(patient=p) if can(m, "clinical") else []
    duplicate = (
        scope(m, M.Patient).filter(phone=p.phone).exclude(pk=p.pk).exists()
        if p.phone
        else False
    )
    return render(
        request,
        "patient_detail.html",
        {
            "title": p.name,
            "patient": p,
            "appointments": appts,
            "notes": notes,
            "files": files,
            "duplicate": duplicate,
        },
    )


@area("clinical", True)
@require_http_methods(["GET", "POST"])
def encounter(request, pk):
    m = request.membership
    a = get_object_or_404(scope(m, M.Appointment), pk=pk)
    require(m, "clinical", True, a.branch, a.doctor)
    if a.status not in ["checked_in", "in_consultation", "completed"]:
        raise PermissionDenied("Clinical notes require an attended appointment.")
    note = M.Encounter.objects.filter(
        organisation=m.organisation, appointment=a
    ).first()
    signed = bool(note and note.signed_at)
    form = F.NoteForm(
        request.POST or None, initial={"body": note.body if note and not signed else ""}
    )
    if signed:
        form.fields.pop("sign")
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            M.Appointment.objects.select_for_update().get(pk=a.pk)
            current = M.Encounter.objects.filter(
                organisation=m.organisation, appointment=a
            ).first()
            if bool(current and current.signed_at) != signed:
                form.add_error(None, "This note changed. Reload before saving.")
            else:
                if signed:
                    obj = M.Addendum.objects.create(
                        organisation=m.organisation,
                        encounter=current,
                        author=m.user,
                        body=form.cleaned_data["body"],
                    )
                else:
                    obj = current or M.Encounter(
                        organisation=m.organisation, appointment=a, author=m.user
                    )
                    obj.body = form.cleaned_data["body"]
                    obj.signed_at = (
                        timezone.now() if form.cleaned_data.get("sign") else None
                    )
                    obj.save()
                S.audit(m, obj, "clinical.note.save")
                messages.success(request, "Clinical record saved.")
                return redirect("appointment_detail", pk=pk)
    return form_page(
        request,
        form,
        "Add signed-note addendum" if signed else "Clinical encounter note",
        f"/appointments/{pk}/",
    )


@area("clinical", True)
@require_http_methods(["GET", "POST"])
def attachment_upload(request, pk):
    p = get_object_or_404(scope(request.membership, M.Patient), pk=pk)
    form = F.AttachmentForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        f = form.cleaned_data["file"]
        obj = M.Attachment.objects.create(
            organisation=request.membership.organisation,
            patient=p,
            file=f,
            name=f.name[:150],
            content_type=f.content_type,
            uploaded_by=request.user,
        )
        S.audit(request.membership, obj, "attachment.upload")
        return redirect("patient_detail", pk=pk)
    return form_page(request, form, "Upload private attachment", f"/patients/{pk}/")


@area("clinical")
def attachment_download(request, pk):
    obj = get_object_or_404(scope(request.membership, M.Attachment), pk=pk)
    audit_read(request.membership, obj)
    return FileResponse(
        obj.file.open("rb"),
        as_attachment=True,
        filename=obj.name,
        content_type=obj.content_type,
    )


@area("recalls")
def recalls(request):
    q = (
        scope(request.membership, M.Recall)
        .select_related("patient", "doctor", "branch")
        .order_by("due")
    )
    if request.GET.get("status") in dict(M.RECALL_STATES):
        q = q.filter(status=request.GET["status"])
    rows = [
        {
            "cells": [
                r.patient.name,
                r.doctor.name,
                r.due,
                r.get_status_display(),
                r.contact_count,
                r.owner.username if r.owner else "Unassigned",
            ],
            "url": f"/recalls/{r.pk}/",
        }
        for r in q[:2000]
    ]
    return table(
        request,
        "Recalls & follow-ups",
        ["Patient", "Clinician", "Due", "Status", "Contacts", "Owner"],
        rows,
        "/recalls/new/",
        subtitle="Clinical timing is approved by a clinician. Reception records contact outcomes and bookings.",
    )


@area("recalls", True)
@require_http_methods(["GET", "POST"])
def recall_new(request):
    m = request.membership
    form = F.RecallForm(
        request.POST or None, member=m, initial={"patient": request.GET.get("patient")}
    )
    if request.method == "POST" and form.is_valid():
        r = form.save()
        S.audit(m, r, "recall.draft")
        return redirect("recall_detail", pk=r.pk)
    return form_page(request, form, "Create recall draft", "/recalls/")


@area("recalls")
@require_http_methods(["GET", "POST"])
def recall_detail(request, pk):
    m = request.membership
    r = get_object_or_404(
        scope(m, M.Recall).select_related("patient", "doctor", "branch", "owner"), pk=pk
    )
    if request.method == "POST":
        a = None
        if request.POST.get("appointment"):
            a = get_object_or_404(
                scope(m, M.Appointment), pk=positive_id(request.POST["appointment"])
            )
        try:
            S.recall_action(
                m, r, request.POST.get("status", ""), a, request.POST.get("outcome", "")
            )
            messages.success(request, "Recall updated.")
            return redirect("recall_detail", pk=pk)
        except ValidationError as exc:
            messages.error(request, "; ".join(exc.messages))
    return render(
        request,
        "recall_detail.html",
        {
            "title": "Recall details",
            "r": r,
            "states": [
                (key, dict(M.RECALL_STATES)[key])
                for key in S.RECALL_TRANSITIONS[r.status]
                if key != "approved" or can(m, "clinical")
            ],
            "visits": scope(m, M.Appointment)
            .filter(patient=r.patient, status__in=S.BLOCKING)
            .order_by("-start")[:50],
        },
    )


@area()
@require_http_methods(["GET", "POST"])
def directory(request, kind, pk=None):
    if kind not in F.DIRECTORIES:
        raise Http404()
    model, fields, title = F.DIRECTORIES[kind]
    m = request.membership
    require(m, "knowledge" if kind == "knowledge" else "settings")
    editing = bool(pk or request.path.endswith("/new/"))
    tabs = [
        ("Doctors", "/directory/doctors/"),
        ("Hours", "/directory/hours/"),
        ("Leave & closures", "/directory/leave/"),
        ("Branches", "/directory/branches/"),
        ("Rooms", "/directory/rooms/"),
    ]
    if editing:
        obj = get_object_or_404(scope(m, model), pk=pk) if pk else None
        form = F.directory_form(kind, m, request.POST or None, instance=obj)
        if request.method == "POST":
            require(m, "knowledge" if kind == "knowledge" else "settings", True)
            if form.is_valid():
                try:
                    with transaction.atomic():
                        M.Organisation.objects.select_for_update().get(
                            pk=m.organisation_id
                        )
                        if (
                            kind == "branches"
                            and not pk
                            and M.Branch.objects.filter(
                                organisation=m.organisation
                            ).count()
                            >= m.organisation.branch_limit
                        ):
                            raise ValidationError("Branch plan limit reached.")
                        obj = form.save(commit=False)
                        if kind == "knowledge":
                            obj.revision = obj.revision + 1 if pk else 1
                            obj.reviewed_at = timezone.now()
                            obj.editor = m.user
                        if kind in ["hours", "leave"]:
                            S.save_schedule(m, obj)
                        else:
                            obj.save()
                            form.save_m2m()
                            S.audit(m, obj, kind + ".save")
                    messages.success(request, "Saved successfully.")
                    return redirect("/directory/" + kind + "/")
                except ValidationError as exc:
                    error(form, exc)
        return form_page(
            request,
            form,
            ("Edit " if pk else "Add ") + title,
            "/directory/" + kind + "/",
        )
    rows = [
        {
            "cells": [
                str(obj),
                *[
                    (str(getattr(obj, f)) if getattr(obj, f) is not None else "—")
                    for f in fields[1:4]
                    if f not in ["branches", "services"]
                ],
            ],
            "url": f"/directory/{kind}/{obj.pk}/",
        }
        for obj in scope(m, model).order_by("pk")[:2000]
    ]
    headers = [
        title,
        *[
            f.replace("_", " ").title()
            for f in fields[1:4]
            if f not in ["branches", "services"]
        ],
    ]
    return table(
        request,
        title,
        headers,
        rows,
        "/directory/" + kind + "/new/",
        tabs if kind != "knowledge" else [],
    )


@area("billing")
def billing(request):
    rows = [
        {
            "cells": [
                i.number,
                i.patient.name,
                dt(i.created_at),
                i.total,
                i.paid - i.refunded,
                i.balance,
            ],
            "url": f"/billing/{i.pk}/",
        }
        for i in scope(request.membership, M.Invoice)
        .select_related("patient")
        .order_by("-created_at")[:2000]
    ]
    if request.GET.get("unbilled") == "1":
        items = (
            scope(request.membership, M.Appointment)
            .filter(invoice__isnull=True, status__in=S.BLOCKING)
            .select_related("patient")
            .order_by("-start")[:2000]
        )
        return table(
            request,
            "Visits awaiting an invoice",
            ["Patient", "Visit", "Service", "Fee"],
            [
                {
                    "cells": [a.patient.name, dt(a.start), a.service_name, a.fee],
                    "url": f"/appointments/{a.pk}/invoice/",
                }
                for a in items
            ],
            tabs=[("Issued invoices", "/billing/")],
        )
    return table(
        request,
        "Billing & receipts",
        ["Invoice", "Patient", "Issued", "Total", "Net collected", "Balance"],
        rows,
        tabs=[("Visits awaiting an invoice", "/billing/?unbilled=1")],
        subtitle="Issue invoices from an appointment. Payment entries are manually recorded, with no gateway verification.",
    )


@area("billing", True)
@require_http_methods(["GET", "POST"])
def invoice_issue(request, pk):
    a = get_object_or_404(scope(request.membership, M.Appointment), pk=pk)
    form = F.InvoiceForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            i = S.issue_invoice(request.membership, a, **form.cleaned_data)
            return redirect("invoice_detail", pk=i.pk)
        except ValidationError as exc:
            error(form, exc)
    return form_page(
        request,
        form,
        "Issue service invoice",
        f"/appointments/{pk}/",
        {"hint": f"Service fee: {a.organisation.currency} {a.fee}"},
    )


@area("billing")
@require_http_methods(["GET", "POST"])
def invoice_detail(request, pk):
    m = request.membership
    i = get_object_or_404(
        scope(m, M.Invoice).select_related("patient", "appointment"), pk=pk
    )
    form = F.PaymentForm(
        request.POST or None,
        initial={"key": uuid.uuid4().hex, "kind": "payment", "method": "Cash"},
    )
    if request.method == "POST" and form.is_valid():
        try:
            S.payment(m, i, **form.cleaned_data)
            messages.success(request, "Billing entry recorded.")
            return redirect("invoice_detail", pk=pk)
        except ValidationError as exc:
            error(form, exc)
    return render(
        request,
        "invoice.html",
        {
            "title": i.number,
            "invoice": i,
            "entries": i.entries.order_by("created_at"),
            "form": form,
        },
    )


@area("billing")
def invoice_pdf(request, pk):
    from .pdf_documents import invoice_document

    invoice = get_object_or_404(
        scope(request.membership, M.Invoice).select_related(
            "patient", "appointment", "organisation"
        ),
        pk=pk,
    )
    audit_read(request.membership, invoice)
    return FileResponse(
        invoice_document(invoice), as_attachment=True, filename=invoice.number + ".pdf"
    )


@area("appointments")
def appointment_pdf(request, pk):
    from .pdf_documents import appointment_document

    appointment = get_object_or_404(scope(request.membership, M.Appointment), pk=pk)
    audit_read(request.membership, appointment)
    return FileResponse(
        appointment_document(appointment),
        as_attachment=True,
        filename="appointment-" + str(pk) + ".pdf",
    )


@area("communications")
def communications(request):
    rows = [
        {
            "cells": [
                o.patient.name,
                dt(o.due),
                o.channel,
                o.status,
                o.attempts,
                o.error,
            ],
            "url": f"/communications/{o.pk}/",
        }
        for o in scope(request.membership, M.Outbox)
        .select_related("patient")
        .order_by("-created_at")[:2000]
    ]
    return table(
        request,
        "Communication outbox",
        ["Patient", "Scheduled", "Channel", "State", "Attempts", "Last result"],
        rows,
        subtitle="Local previews are never sent. Accepted means provider acknowledgement; delivered requires a verified callback.",
    )


@area("communications")
@require_http_methods(["GET", "POST"])
def communication_detail(request, pk):
    m = request.membership
    o = get_object_or_404(scope(m, M.Outbox), pk=pk)
    if request.method == "POST":
        require(m, "communications", True)
        with transaction.atomic():
            o = M.Outbox.objects.select_for_update().get(pk=pk)
            if o.status in ["failed", "unconfigured"]:
                o.status = "pending"
                o.attempts = 0
                o.due = timezone.now()
                o.save()
                S.audit(m, o, "message.retry")
                messages.success(
                    request,
                    "Retry queued; current consent and appointment state will be checked again.",
                )
            elif o.status == "uncertain":
                messages.error(
                    request,
                    "Delivery is uncertain. Confirm the outcome with the provider before sending a separate message.",
                )
        return redirect("communication_detail", pk=pk)
    return render(
        request,
        "communication.html",
        {
            "title": "Message details",
            "message_item": o,
            "attempts": o.delivery_attempts.order_by("-created_at"),
        },
    )


@area("communications")
@require_http_methods(["GET", "POST"])
def carebot_inbox(request):
    m = request.membership
    if request.method == "POST":
        require(m, "communications", True)
        obj = get_object_or_404(scope(m, M.Handover), pk=positive_id(request.POST.get("handover")))
        status = request.POST.get("status")
        if status in ["assigned", "closed"]:
            obj.owner = m.user
            obj.status = status
            obj.save()
            S.audit(m, obj, "handover." + status)
        return redirect("/carebot/")
    items = (
        scope(m, M.Handover)
        .select_related("owner", "session")
        .order_by("-created_at")[:100]
    )
    return render(
        request,
        "carebot.html",
        {
            "title": "CareBot inbox",
            "items": items,
            "mode": "Live FAQ explanation enabled"
            if m.organisation.bot_live and settings.AI_API_KEY and settings.AI_MODEL
            else "Local assistant mode",
        },
    )


@area("reports")
def reports(request):
    from .reporting import dataset

    data = dataset(request)
    return render(
        request,
        "reports.html",
        {
            "title": "Clinic reports",
            "data": data,
            "query": request.GET.urlencode(),
            "page": paged(request, data["rows"]),
        },
    )


@area("reports")
def report_export(request):
    from .reporting import dataset

    data = dataset(request)
    if data["truncated"]:
        return HttpResponseBadRequest(
            "This selection exceeds 2000 rows. Narrow your date and branch filters before exporting; no partial export was created."
        )

    def safe(value):
        if isinstance(value, (int, float, Decimal)):
            return value
        value = str(value)
        return (
            "'" + value
            if value.lstrip().startswith(("=", "+", "-", "@"))
            or value.startswith(("\t", "\r"))
            else value
        )

    if request.GET.get("format") == "xlsx":
        from openpyxl import Workbook

        book = Workbook()
        sheet = book.active
        sheet.title = data["kind"].title()
        sheet.append(data["headers"])
        for row in data["rows"]:
            sheet.append([safe(v) for v in row])
        buf = io.BytesIO()
        book.save(buf)
        buf.seek(0)
        response = FileResponse(
            buf, as_attachment=True, filename=data["kind"] + ".xlsx"
        )
    else:
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = (
            'attachment; filename="' + data["kind"] + '.csv"'
        )
        writer = csv.writer(response)
        writer.writerow(data["headers"])
        for row in data["rows"]:
            writer.writerow([safe(v) for v in row])
    S.audit(
        request.membership,
        request.membership,
        "report.export",
        data["kind"] + "; " + str(data["count"]) + " rows",
    )
    return response


@area("audit")
def audit_log(request):
    q = (
        M.Audit.objects.filter(organisation=request.membership.organisation)
        .select_related("actor")
        .order_by("-created_at")[:2000]
    )
    return table(
        request,
        "Audit history",
        ["When", "Actor", "Action", "Record", "Reason"],
        [
            {
                "cells": [
                    dt(x.created_at),
                    x.actor.username if x.actor else "Public / system",
                    x.action,
                    x.object_type + " #" + x.object_id,
                    x.reason,
                ]
            }
            for x in q
        ],
        subtitle="Application-protected append-only history. No passwords or clinical note bodies are stored here.",
    )


@area("staff")
@require_http_methods(["GET", "POST"])
def team(request):
    m = request.membership
    form = F.StaffForm(request.POST or None, member=m)
    if request.method == "POST":
        require(m, "staff", True)
        if request.POST.get("deactivate"):
            person = get_object_or_404(
                M.Membership, organisation=m.organisation, pk=positive_id(request.POST["deactivate"])
            )
            if person.pk == m.pk:
                messages.error(
                    request, "You cannot deactivate your current membership."
                )
            else:
                person.active = False
                person.save()
                S.audit(m, person, "membership.deactivate")
                messages.success(request, "Clinic membership deactivated.")
            return redirect("/team/")
        if form.is_valid():
            with transaction.atomic():
                M.Organisation.objects.select_for_update().get(pk=m.organisation_id)
                if (
                    M.Membership.objects.filter(
                        organisation=m.organisation, active=True
                    ).count()
                    >= m.organisation.user_limit
                ):
                    form.add_error(None, "Plan user limit reached.")
                else:
                    d = form.cleaned_data
                    u = get_user_model().objects.create_user(
                        d["username"], d["email"], d["password"], first_name=d["name"]
                    )
                    person = M.Membership.objects.create(
                        organisation=m.organisation,
                        user=u,
                        role=d["role"],
                        clinical_access=d["clinical_access"],
                    )
                    person.branches.set(d["branches"])
                    S.audit(m, person, "membership.create")
                    messages.success(
                        request, "Staff account created. Share credentials securely."
                    )
                    return redirect("/team/")
    return render(
        request,
        "team.html",
        {
            "title": "Team & access",
            "form": form,
            "people": M.Membership.objects.filter(
                organisation=m.organisation
            ).select_related("user"),
        },
    )


@area("settings")
@require_http_methods(["GET", "POST"])
def clinic_settings(request):
    form = F.SettingsForm(
        request.POST or None, instance=request.membership.organisation
    )
    if request.method == "POST":
        require(request.membership, "settings", True)
        if form.is_valid():
            obj = form.save()
            S.audit(request.membership, request.membership, "settings.update")
            messages.success(request, "Clinic settings saved.")
            return redirect("/settings/")
    return form_page(
        request,
        form,
        "Clinic settings",
        "/",
        {
            "hint": "Reminder offsets are in minutes. Live CareBot needs a configured AI key/model. Existing appointments keep their recorded times and fees."
        },
    )


@area()
def help_page(request):
    return render(request, "help.html", {"title": "Help & workflows"})


@login_required
@require_http_methods(["GET", "POST"])
def platform(request):
    if not request.user.is_superuser:
        raise PermissionDenied()

    class PlatformForm(forms.ModelForm):
        class Meta:
            model = M.Organisation
            fields = [
                "name",
                "slug",
                "status",
                "trial_until",
                "user_limit",
                "branch_limit",
            ]

    obj = (
        get_object_or_404(M.Organisation, pk=request.GET["id"])
        if request.GET.get("id", "").isdigit()
        else None
    )
    form = PlatformForm(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(
            request,
            "Clinic metadata saved. Use create_clinic_owner to initialise a new clinic owner.",
        )
        return redirect("/platform/")
    return render(
        request,
        "platform.html",
        {
            "title": "Platform administration",
            "form": form,
            "clinics": M.Organisation.objects.all().order_by("name"),
        },
    )


from django.contrib.auth.views import PasswordResetView


class ThrottledPasswordResetView(PasswordResetView):
    template_name = "registration/password_reset.html"
    email_template_name = "registration/password_reset_email.txt"
    subject_template_name = "registration/password_reset_subject.txt"

    def post(self, request, *args, **kwargs):
        if not throttle("reset-ip:" + request.META.get("REMOTE_ADDR", ""), 5, 900):
            return redirect("password_reset_done")
        return super().post(request, *args, **kwargs)


@area("staff", True)
@require_http_methods(["GET", "POST"])
def staff_access(request, pk):
    m = request.membership
    person = get_object_or_404(M.Membership, organisation=m.organisation, pk=pk)
    Form = forms.modelform_factory(
        M.Membership, fields=["role", "branches", "clinical_access", "active"]
    )
    form = Form(request.POST or None, instance=person)
    form.fields["branches"].queryset = branches(m)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            M.Organisation.objects.select_for_update().get(pk=m.organisation_id)
            if person.pk == m.pk and (
                not form.cleaned_data["active"] or form.cleaned_data["role"] != "owner"
            ):
                form.add_error(
                    None,
                    "Keep your own administrator membership active. Another administrator may change it.",
                )
            elif (
                form.cleaned_data["active"]
                and not M.Membership.objects.get(pk=person.pk).active
                and M.Membership.objects.filter(
                    organisation=m.organisation, active=True
                ).count()
                >= m.organisation.user_limit
            ):
                form.add_error(None, "Plan user limit reached.")
            else:
                person = form.save()
                S.audit(m, person, "membership.permissions_update")
                messages.success(
                    request, "Access updated. Changes apply on the next request."
                )
                return redirect("/team/")
    return form_page(request, form, "Edit access: " + person.user.username, "/team/")


@area("patients")
def patient_export(request):
    query = scope(request.membership, M.Patient).order_by("name")
    if query.count() > 2000:
        return HttpResponseBadRequest(
            "Export supports 2000 patient records at a time. Use the operator-managed export procedure for larger clinics."
        )
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="patient_demographics.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            "Record",
            "Name",
            "Birth date",
            "Phone",
            "Email",
            "Language",
            "Channel",
            "Appointment consent",
            "Recall consent",
            "Active",
        ]
    )
    for p in query:
        values = [
            p.number,
            p.name,
            str(p.birth_date or ""),
            p.phone,
            p.email,
            p.language,
            p.channel,
            p.appointment_consent,
            p.recall_consent,
            p.active,
        ]
        writer.writerow(
            [
                "'" + str(v)
                if str(v).lstrip().startswith(("=", "+", "-", "@"))
                else str(v)
                for v in values
            ]
        )
    S.audit(
        request.membership,
        request.membership,
        "patients.export",
        str(query.count()) + " demographics; no clinical notes",
    )
    return response
