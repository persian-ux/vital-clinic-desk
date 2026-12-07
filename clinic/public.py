import hashlib, hmac, json, secrets, uuid
from datetime import date, timedelta
from django.conf import settings
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from django.http import JsonResponse, HttpResponse, HttpResponseBadRequest, Http404
from django.shortcuts import redirect, get_object_or_404
from .presentation import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST
from . import models as M, forms as F, services as S
from .access import scope, require
from .security import throttle
from .views import area, error


def public_org(slug):
    org = get_object_or_404(
        M.Organisation, slug=slug, status="active", public_booking=True
    )
    if not org.writable:
        raise Http404()
    return org


def public_limit(request, key, limit=30):
    return throttle(key + ":" + request.META.get("REMOTE_ADDR", ""), limit, 60)


@require_http_methods(["GET", "POST"])
def booking(request, slug):
    org = public_org(slug)
    if not public_limit(request, "booking:" + slug, 30):
        return HttpResponse("Too many requests. Try again shortly.", status=429)
    sessionkey = "booking_nonce_" + slug
    if not request.session.session_key:
        request.session.create()
    nonce = request.session.get(sessionkey)
    if request.method == "GET" or not nonce:
        nonce = uuid.uuid4().hex
        request.session[sessionkey] = nonce
    form = F.AppointmentForm(request.POST or None, org=org, initial={"key": nonce})
    person = F.PublicPatientForm(request.POST or None)
    if request.method == "POST" and form.is_valid() and person.is_valid():
        d = form.cleaned_data
        p = person.cleaned_data
        if p["website"] or not secrets.compare_digest(d["key"], nonce):
            return HttpResponseBadRequest("Invalid booking request.")
        try:
            with transaction.atomic():
                M.Organisation.objects.select_for_update().get(pk=org.pk)
                existing = M.ActionKey.objects.filter(
                    organisation=org, key="public:" + nonce
                ).first()
                if existing and existing.result_id:
                    return render(request, "booking_success.html", {"public_org": org})
                patient = S.new_patient(
                    None,
                    {
                        "name": p["name"],
                        "phone": p["phone"],
                        "email": p["email"],
                        "appointment_consent": True,
                        "recall_consent": False,
                        "channel": "preview",
                    },
                    org=org,
                    public=True,
                )
                S.book(
                    None,
                    patient,
                    d["doctor"],
                    d["branch"],
                    d["service"],
                    S.local_instant(d["start"], d["branch"].timezone),
                    "public:" + nonce,
                    public=True,
                )
            return render(request, "booking_success.html", {"public_org": org})
        except ValidationError as exc:
            error(form, exc)
    return render(
        request,
        "booking.html",
        {
            "title": "Request an appointment",
            "public_org": org,
            "form": form,
            "person_form": person,
        },
    )


def public_slots(request, slug):
    org = public_org(slug)
    if not public_limit(request, "slots:" + slug, 60):
        return JsonResponse({"error": "Try again shortly."}, status=429)
    try:
        doctor = get_object_or_404(
            M.Doctor, organisation=org, active=True, pk=request.GET.get("doctor")
        )
        branch = get_object_or_404(
            M.Branch, organisation=org, active=True, pk=request.GET.get("branch")
        )
        service = get_object_or_404(
            M.Service, organisation=org, active=True, pk=request.GET.get("service")
        )
        day = date.fromisoformat(request.GET.get("date", ""))
    except (ValueError, TypeError):
        return JsonResponse(
            {"error": "Choose doctor, branch, service and date."}, status=400
        )
    return JsonResponse({"slots": S.slots(org, doctor, branch, service, day)})


@require_POST
def chat(request, slug):
    from .carebot import answer

    org = public_org(slug)
    if not public_limit(request, "chat:" + slug, 15):
        return JsonResponse(
            {"error": "Please wait before sending another message."}, status=429
        )
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeError):
        return JsonResponse({"error": "Invalid message."}, status=400)
    if not isinstance(data, dict):
        return JsonResponse({"error": "Invalid message."}, status=400)
    text = str(data.get("message", "")).strip()[:500]
    if not text:
        return JsonResponse({"error": "Enter a message."}, status=400)
    if not request.session.session_key:
        request.session.create()
    browser_key = hashlib.sha256(request.session.session_key.encode()).hexdigest()
    token = request.session.get("bot:" + slug)
    session = (
        M.BotSession.objects.filter(
            organisation=org, browser_key=browser_key, token=token
        ).first()
        if token
        else None
    )
    if not session:
        session = M.BotSession.objects.create(organisation=org, browser_key=browser_key)
        request.session["bot:" + slug] = str(session.token)
    if M.BotMessage.objects.filter(session=session).count() >= 200:
        return JsonResponse(
            {"error": "Conversation limit reached. Please contact reception."},
            status=429,
        )
    # Staff should avoid collecting medical details in this administrative channel.
    M.BotMessage.objects.create(
        organisation=org, session=session, role="user", text=text
    )
    response, action = answer(org, text)
    M.BotMessage.objects.create(
        organisation=org, session=session, role="assistant", text=response
    )
    session.save()
    if data.get("handover"):
        contact = str(data.get("contact", ""))[:180]
        M.Handover.objects.get_or_create(
            organisation=org,
            session=session,
            status="open",
            defaults={
                "reason": "Administrative assistance requested",
                "contact": contact,
            },
        )
        response = "Your administrative request has been passed to reception. They will respond using the contact details you supplied."
        action = ""
    return JsonResponse(
        {
            "answer": response,
            "action": action,
            "booking_url": "/book/" + slug + "/",
            "mode": "Local assistant mode"
            if not org.bot_live or not settings.AI_API_KEY
            else "FAQ assistant",
        }
    )


@area("appointments", True)
@require_POST
@transaction.atomic
def issue_link(request, pk):
    M.Organisation.objects.select_for_update().get(
        pk=request.membership.organisation_id
    )
    require(request.membership, "appointments", True)
    a = get_object_or_404(scope(request.membership, M.Appointment), pk=pk)
    if a.status not in ["requested", "confirmed"]:
        return HttpResponseBadRequest(
            "Only upcoming requested or confirmed visits support links."
        )
    M.PatientLink.objects.filter(appointment=a, used=False).update(used=True)
    token = secrets.token_urlsafe(32)
    link = M.PatientLink.objects.create(
        organisation=a.organisation,
        appointment=a,
        token_hash=hashlib.sha256(token.encode()).hexdigest(),
        expires=timezone.now() + timedelta(hours=72),
    )
    url = settings.PUBLIC_BASE_URL + "/manage/" + token + "/"
    # Requested bookings use staff share rather than an appointment reminder.
    S.audit(request.membership, link, "self_service.issue")
    return render(
        request,
        "share_link.html",
        {
            "title": "Secure appointment link",
            "link_url": url,
            "a": a,
            "expires": link.expires,
        },
    )


@require_http_methods(["GET", "POST"])
def manage_link(request, token):
    if not public_limit(request, "manage", 30):
        return HttpResponse("Try again later.", status=429)
    digest = hashlib.sha256(token.encode()).hexdigest()
    link = get_object_or_404(
        M.PatientLink.objects.select_related(
            "appointment__branch",
            "appointment__doctor",
            "appointment__service",
            "organisation",
        ),
        token_hash=digest,
        used=False,
        expires__gt=timezone.now(),
        organisation__status="active",
    )
    a = link.appointment
    problem = ""
    done = False
    if request.method == "POST":
        try:
            with transaction.atomic():
                org = M.Organisation.objects.select_for_update().get(
                    pk=link.organisation_id
                )
                if not org.writable:
                    raise ValidationError("Contact reception for this change.")
                M.Doctor.objects.select_for_update().get(pk=a.doctor_id)
                if a.room_id:
                    M.Room.objects.select_for_update().get(pk=a.room_id)
                link = M.PatientLink.objects.select_for_update().get(pk=link.pk)
                a = M.Appointment.objects.select_for_update().get(pk=a.pk)
                if link.used or link.expires <= timezone.now():
                    raise ValidationError("This link has expired or was already used.")
                if a.status not in ["requested", "confirmed"]:
                    raise ValidationError("Contact reception for this change.")
                if a.start <= timezone.now() + timedelta(
                    minutes=org.self_service_cutoff
                ):
                    raise ValidationError(
                        "The self-service cutoff has passed. Contact reception."
                    )
                action = request.POST.get("action")
                if action == "cancel":
                    a.status = "cancelled"
                    a.reason = "Patient cancelled using secure link"
                elif action in ["confirm", "reschedule"]:
                    start = (
                        S.local_instant(
                            request.POST.get("start", ""), a.branch.timezone
                        )
                        if action == "reschedule"
                        else a.start
                    )
                    end, bs, be = S.valid_slot(
                        org,
                        a.doctor,
                        a.branch,
                        a.service,
                        start,
                        a.room,
                        exclude=a.pk,
                        snapshot=a,
                    )
                    a.start = start
                    a.end = end
                    a.blocked_start = bs
                    a.blocked_end = be
                    a.status = "confirmed"
                else:
                    raise ValidationError("Choose an action.")
                a.revision += 1
                a.save()
                link.used = True
                link.save()
                M.Outbox.objects.filter(appointment=a, status__in=S.PENDING).update(
                    status="cancelled", error="Patient self-service change"
                )
                S.reminders(a)
                S.event(None, a, "self_service." + action)
                done = True
        except (ValidationError, ValueError) as exc:
            problem = (
                "; ".join(exc.messages)
                if isinstance(exc, ValidationError)
                else "Enter a valid date and time."
            )
    return render(
        request,
        "manage_link.html",
        {
            "title": "Manage your appointment",
            "public_org": link.organisation,
            "a": a,
            "problem": problem,
            "done": done,
        },
    )


@csrf_exempt
@require_http_methods(["GET", "POST"])
def whatsapp_webhook(request):
    if request.method == "GET":
        supplied = request.GET.get("hub.verify_token", "")
        if (
            settings.WHATSAPP_VERIFY_TOKEN
            and secrets.compare_digest(supplied, settings.WHATSAPP_VERIFY_TOKEN)
            and request.GET.get("hub.mode") == "subscribe"
        ):
            return HttpResponse(request.GET.get("hub.challenge", ""))
        return HttpResponse(status=403)
    if not settings.WHATSAPP_APP_SECRET:
        return HttpResponse(status=503)
    expected = (
        "sha256="
        + hmac.new(
            settings.WHATSAPP_APP_SECRET.encode(), request.body, hashlib.sha256
        ).hexdigest()
    )
    if not hmac.compare_digest(
        expected, request.headers.get("X-Hub-Signature-256", "")
    ):
        return HttpResponse(status=403)
    try:
        body = json.loads(request.body)
    except ValueError:
        return HttpResponseBadRequest()
    if not isinstance(body, dict) or not isinstance(body.get("entry", []), list):
        return HttpResponseBadRequest()
    for entry in body.get("entry", []):
        if not isinstance(entry, dict):
            return HttpResponseBadRequest()
        for change in entry.get("changes", []):
            value = change.get("value", {})
            if (
                str(value.get("metadata", {}).get("phone_number_id", ""))
                != settings.WHATSAPP_PHONE_ID
            ):
                continue
            for status in value.get("statuses", []):
                ref = status.get("id")
                state = status.get("status")
                with transaction.atomic():
                    msg = (
                        M.Outbox.objects.select_for_update()
                        .filter(
                            organisation__slug=settings.WHATSAPP_ORG_SLUG,
                            provider_id=ref,
                        )
                        .exclude(provider_id="")
                        .first()
                    )
                    if not msg:
                        continue
                    order = {"accepted": 0, "sent": 1, "delivered": 2, "read": 3}
                    if state in order and order[state] > order.get(msg.status, -1):
                        msg.status = state
                        msg.save()
                        M.DeliveryAttempt.objects.create(
                            organisation=msg.organisation,
                            message=msg,
                            state=state,
                            detail="Verified provider callback",
                        )
                    elif state == "failed" and msg.status not in [
                        "delivered",
                        "read",
                        "failed",
                    ]:
                        msg.status = "failed"
                        msg.error = "Provider reported delivery failure"
                        msg.save()
    return HttpResponse("ok")
