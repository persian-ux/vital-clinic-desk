"""Optional fictional fixtures. Never updates a pre-existing organisation."""

import secrets, os
from pathlib import Path
from datetime import datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from clinic import models as M, services as S


class Command(BaseCommand):
    help = "Create two fictional demo clinics; generate installation-specific demo logins locally."

    def handle(self, *args, **options):
        credentials = []
        with transaction.atomic():
            for index in [1, 2]:
                slug = "vital-demo" if index == 1 else "harbour-demo"
                if M.Organisation.objects.filter(slug=slug).exists():
                    self.stdout.write(
                        f"{slug}: already exists; no records or passwords changed."
                    )
                    continue
                org = M.Organisation.objects.create(
                    name="Vital Demo Clinic" if index == 1 else "Harbour Demo Dental",
                    slug=slug,
                    is_demo=True,
                    address="Fictional Demonstration Avenue, Lahore",
                    phone="Demo only: no real contact",
                    email="reception@example.invalid",
                    reminders=[1440, 120],
                )
                branch = M.Branch.objects.create(
                    organisation=org, name="Central branch", address=org.address
                )
                branch2 = M.Branch.objects.create(
                    organisation=org,
                    name="Garden branch",
                    address="Fictional Garden Road",
                )
                service = M.Service.objects.create(
                    organisation=org, name="General consultation", duration=30, fee=2000
                )
                dental = M.Service.objects.create(
                    organisation=org,
                    name="Dental review",
                    duration=45,
                    buffer_after=15,
                    fee=3500,
                )
                role_members = {}
                for role in [
                    "owner",
                    "doctor",
                    "reception",
                    "cashier",
                    "nurse",
                    "viewer",
                ]:
                    username = ("demo." if index == 1 else "harbour.") + role
                    if get_user_model().objects.filter(username=username).exists():
                        raise CommandError(
                            f"Username {username} is already in use. No demo records created."
                        )
                    password = secrets.token_urlsafe(18)
                    user = get_user_model().objects.create_user(
                        username,
                        email=username + "@example.invalid",
                        password=password,
                        first_name="Demo " + dict(M.ROLES)[role],
                    )
                    member = M.Membership.objects.create(
                        organisation=org, user=user, role=role
                    )
                    member.branches.set(
                        [branch, branch2] if role in ["owner", "doctor"] else [branch]
                    )
                    role_members[role] = member
                    credentials.append(f"{username} : {password}")
                owner = role_members["owner"]
                doctor = M.Doctor.objects.create(
                    organisation=org,
                    name="Dr Amina Farooq (fictional)",
                    specialty="General clinician",
                    user=role_members["doctor"].user,
                )
                other = M.Doctor.objects.create(
                    organisation=org,
                    name="Dr Hassan Mir (fictional)",
                    specialty="Dental care",
                )
                for d in [doctor, other]:
                    d.branches.set([branch, branch2])
                    d.services.set([service, dental])
                    for b in [branch, branch2]:
                        for weekday in range(7):
                            M.WorkingHours.objects.create(
                                organisation=org,
                                doctor=d,
                                branch=b,
                                weekday=weekday,
                                start=time(8),
                                end=time(19),
                            )
                room = M.Room.objects.create(
                    organisation=org, branch=branch, name="Consultation 01"
                )
                M.Room.objects.create(
                    organisation=org, branch=branch2, name="Consultation 02"
                )
                names = [
                    "Sara Ahmed",
                    "Umar Ahmed",
                    "Noor Iqbal",
                    "Ali Raza",
                    "Maha Saleem",
                    "Hira Javed",
                    "Bilal Khan",
                    "Ayesha Noor",
                    "Daniyal Shah",
                    "Zoya Malik",
                    "Hamza Ali",
                    "Fatima Mir",
                ]
                patients = []
                for n, name in enumerate(names):
                    p = S.new_patient(
                        owner,
                        {
                            "name": name + " (fictional)",
                            "phone": "+920000000001"
                            if n < 2
                            else f"+9200000000{n + 1:02}",
                            "email": f"patient{n + 1}@example.invalid",
                            "language": ["en", "ur", "roman"][n % 3],
                            "channel": "preview",
                            "appointment_consent": True,
                            "recall_consent": n % 3 != 0,
                            "guardian": "Shared family contact" if n < 2 else "",
                        },
                    )
                    patients.append(p)
                now = timezone.now()
                local = now.astimezone(ZoneInfo(org.timezone))
                today = local.date()
                statuses = [
                    "completed",
                    "completed",
                    "cancelled",
                    "no_show",
                    "completed",
                    "checked_in",
                    "in_consultation",
                    "confirmed",
                ]
                for n, status in enumerate(statuses):
                    # Historical fixtures are created directly ONLY in a newly created demo organisation.
                    start = S.local_instant(
                        datetime.combine(
                            today - timedelta(days=1) if n < 5 else today, time(8 + n)
                        ),
                        branch.timezone,
                    )
                    if status in ["checked_in", "in_consultation"]:
                        start = now - timedelta(minutes=15 + 60 * (n - 5))
                    if status == "confirmed":
                        start = now + timedelta(hours=1)
                    d = other if n in [5, 7] else doctor
                    a = M.Appointment.objects.create(
                        organisation=org,
                        patient=patients[n],
                        doctor=d,
                        branch=branch,
                        service=service,
                        start=start,
                        end=start + timedelta(minutes=30),
                        blocked_start=start,
                        blocked_end=start + timedelta(minutes=30),
                        fee=2000,
                        duration=30,
                        service_name=service.name,
                        status=status,
                        source="demo",
                        completed_at=start + timedelta(minutes=30)
                        if status == "completed"
                        else None,
                        checked_in_at=start
                        if status in ["checked_in", "in_consultation"]
                        else None,
                    )
                    S.event(owner, a, "demo_fixture", f"Fictional {status} appointment")
                    if status == "completed" and d == doctor:
                        M.Encounter.objects.create(
                            organisation=org,
                            appointment=a,
                            author=role_members["doctor"].user,
                            body="Fictional demonstration encounter. No real patient information.",
                            signed_at=start + timedelta(minutes=30),
                        )
                    if status in ["completed", "confirmed"]:
                        invoice = S.issue_invoice(owner, a)
                        S.payment(
                            owner,
                            invoice,
                            Decimal("500") if n == 0 else Decimal("2000"),
                            "payment",
                            "Cash",
                            "Demo entry",
                            "",
                            f"demo-pay-{a.pk}",
                        )
                for n in range(8):
                    start = S.local_instant(
                        datetime.combine(
                            today + timedelta(days=1 + n // 4), time(9 + (n % 4) * 2)
                        ),
                        branch.timezone,
                    )
                    a = S.book(
                        owner,
                        patients[(n + 4) % 12],
                        doctor if n % 2 == 0 else other,
                        branch if n != 6 else branch2,
                        service,
                        start,
                        f"demo-book-{n}",
                    )
                    if n % 3 == 0:
                        M.Appointment.objects.filter(pk=a.pk).update(status="requested")
                        M.Outbox.objects.filter(appointment=a).update(
                            status="cancelled", error="Demo requested fixture"
                        )
                closure_start = S.local_instant(
                    datetime.combine(today + timedelta(days=20), time(8)),
                    branch.timezone,
                )
                M.Unavailability.objects.create(
                    organisation=org,
                    branch=branch,
                    start=closure_start,
                    end=closure_start + timedelta(hours=11),
                    reason="Demo branch holiday",
                )
                M.Unavailability.objects.create(
                    organisation=org,
                    doctor=doctor,
                    start=closure_start + timedelta(days=1),
                    end=closure_start + timedelta(days=2),
                    reason="Demo clinician leave",
                )
                for n, state in enumerate(
                    ["due", "approved", "paused", "contacted", "draft"]
                ):
                    M.Recall.objects.create(
                        organisation=org,
                        patient=patients[n + 1],
                        doctor=doctor,
                        branch=branch,
                        due=today + timedelta(days=n - 2),
                        status=state,
                        approved_by=role_members["doctor"].user
                        if state != "draft"
                        else None,
                        approved_at=now if state != "draft" else None,
                        owner=owner.user if state == "contacted" else None,
                        outcome="Demo patient will call back"
                        if state == "contacted"
                        else "",
                    )
                faqs = [
                    (
                        "en",
                        "When is the clinic open?",
                        "hours,timing,open",
                        "Our demo clinic is open 08:00–19:00. Available appointment times depend on the clinician schedule.",
                    ),
                    (
                        "en",
                        "What is your cancellation policy?",
                        "cancellation,cancel policy",
                        "Contact reception for cancellations. Secure appointment links close 2 hours before a visit.",
                    ),
                    (
                        "en",
                        "How much is a consultation?",
                        "fee,price,cost",
                        "A general consultation at this demonstration clinic costs PKR 2,000.",
                    ),
                    (
                        "ur",
                        "کلینک کب کھلتا ہے؟",
                        "اوقات,کھلتا",
                        "نمائشی کلینک صبح ۸ بجے سے شام ۷ بجے تک کھلا ہے۔ ملاقات کا وقت استقبالیہ سے تصدیق کروائیں۔",
                    ),
                    (
                        "roman",
                        "Clinic ka time kya hai?",
                        "kab khulta,timing kya,time kya",
                        "Demo clinic subah 8 se shaam 7 baje tak khula hai. Appointment reception ki tasdeeq ke baad confirm hoti hai.",
                    ),
                ]
                for lang, q, k, a in faqs:
                    M.Knowledge.objects.create(
                        organisation=org,
                        question=q,
                        keywords=k,
                        answer=a,
                        language=lang,
                        published=True,
                        editor=owner.user,
                    )
                M.Knowledge.objects.create(
                    organisation=org,
                    question="Internal reception guidance",
                    answer="Fictional internal guidance. Never shown publicly.",
                    internal=True,
                    published=True,
                    editor=owner.user,
                )
                session = M.BotSession.objects.create(
                    organisation=org, browser_key="demo-fixture"
                )
                M.BotMessage.objects.create(
                    organisation=org,
                    session=session,
                    role="user",
                    text="Can reception help me choose a service?",
                )
                M.BotMessage.objects.create(
                    organisation=org,
                    session=session,
                    role="assistant",
                    text="Your request has been passed to reception. This is a fictional handover.",
                )
                M.Handover.objects.create(
                    organisation=org,
                    session=session,
                    contact="demo@example.invalid",
                    reason="Fictional service enquiry",
                )
                S.audit(
                    owner,
                    owner,
                    "demo.seed",
                    "Fictional fixtures; external delivery disabled",
                )
                self.stdout.write(
                    f"{slug}: created 12 fictional patients and 16 appointments, with recalls, billing and local FAQs."
                )
        if credentials:
            path = settings.BASE_DIR / ".demo_credentials.txt"
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as f:
                f.write(
                    "\nGenerated "
                    + timezone.now().isoformat()
                    + " — FICTIONAL DEMO ONLY\n"
                    + "\n".join(credentials)
                    + "\n"
                )
            self.stdout.write(
                "Unique demo credentials saved to .demo_credentials.txt in the project folder. Keep it private, then delete after storing your passwords safely."
            )
        self.stdout.write(
            "All demo delivery remains Preview only. Local address: http://localhost:3000"
        )
