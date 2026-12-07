import uuid
from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def valid_timezone(value):
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValidationError("Use a valid IANA timezone, such as Asia/Karachi.")


class Organisation(models.Model):
    name = models.CharField(max_length=140)
    slug = models.SlugField(unique=True)
    timezone = models.CharField(
        max_length=60, default="Asia/Karachi", validators=[valid_timezone]
    )
    currency = models.CharField(max_length=3, default="PKR")
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    status = models.CharField(
        max_length=15,
        choices=[
            ("active", "Active"),
            ("expired", "Expired - read only"),
            ("suspended", "Suspended"),
        ],
        default="active",
    )
    trial_until = models.DateField(null=True, blank=True)
    user_limit = models.PositiveIntegerField(default=25)
    branch_limit = models.PositiveIntegerField(default=5)
    booking_horizon = models.PositiveIntegerField(default=90)
    minimum_notice = models.PositiveIntegerField(default=30)
    slot_increment = models.PositiveSmallIntegerField(default=15)
    no_show_grace = models.PositiveIntegerField(default=15)
    self_service_cutoff = models.PositiveIntegerField(default=120)
    reminders = models.JSONField(default=list, blank=True)
    quiet_start = models.PositiveSmallIntegerField(default=21)
    quiet_end = models.PositiveSmallIntegerField(default=8)
    public_booking = models.BooleanField(default=True)
    bot_live = models.BooleanField(default=False)
    is_demo = models.BooleanField(default=False)
    emergency_notice = models.CharField(
        max_length=400,
        default="For a medical emergency, contact your local emergency service or nearest emergency department. This assistant cannot assess symptoms.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    @property
    def writable(self):
        return self.status == "active" and (
            not self.trial_until or self.trial_until >= timezone.localdate()
        )


class Owned(models.Model):
    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        for field in self._meta.fields:
            if (
                isinstance(field, models.ForeignKey)
                and field.name != "organisation"
                and getattr(self, field.attname, None)
            ):
                obj = getattr(self, field.name)
                if (
                    hasattr(obj, "organisation_id")
                    and obj.organisation_id != self.organisation_id
                ):
                    raise ValidationError(
                        {field.name: "This record belongs to another clinic."}
                    )

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)


class Branch(Owned):
    name = models.CharField(max_length=120)
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    timezone = models.CharField(
        max_length=60, default="Asia/Karachi", validators=[valid_timezone]
    )
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


ROLES = [
    ("owner", "Clinic administrator"),
    ("doctor", "Doctor"),
    ("reception", "Receptionist"),
    ("nurse", "Nurse / assistant"),
    ("cashier", "Accountant / cashier"),
    ("viewer", "Report viewer"),
]


class Membership(Owned):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    role = models.CharField(max_length=15, choices=ROLES)
    branches = models.ManyToManyField(Branch, blank=True)
    active = models.BooleanField(default=True)
    clinical_access = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "user"], name="member_org_user"
            )
        ]

    def __str__(self):
        return self.user.get_full_name() or self.user.username


class SecurityProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    secret = models.TextField(blank=True)
    recovery = models.JSONField(default=list)
    last_counter = models.BigIntegerField(default=-1)


class Throttle(models.Model):
    key = models.CharField(max_length=64, unique=True)
    count = models.PositiveIntegerField(default=0)
    start = models.DateTimeField(default=timezone.now)


class Service(Owned):
    name = models.CharField(max_length=120)
    duration = models.PositiveIntegerField(default=30)
    buffer_before = models.PositiveIntegerField(default=0)
    buffer_after = models.PositiveIntegerField(default=0)
    fee = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(duration__gt=0), name="service_duration_positive"
            ),
            models.CheckConstraint(
                condition=models.Q(fee__gte=0), name="service_fee_nonnegative"
            ),
        ]

    def __str__(self):
        return self.name


class Doctor(Owned):
    name = models.CharField(max_length=120)
    specialty = models.CharField(max_length=120, blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True
    )
    branches = models.ManyToManyField(Branch)
    services = models.ManyToManyField(Service)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Room(Owned):
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT)
    name = models.CharField(max_length=100)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class WorkingHours(Owned):
    doctor = models.ForeignKey(Doctor, on_delete=models.PROTECT)
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT)
    weekday = models.PositiveSmallIntegerField(
        choices=list(
            enumerate(
                [
                    "Monday",
                    "Tuesday",
                    "Wednesday",
                    "Thursday",
                    "Friday",
                    "Saturday",
                    "Sunday",
                ]
            )
        )
    )
    start = models.TimeField()
    end = models.TimeField()
    effective_from = models.DateField(null=True, blank=True)
    effective_to = models.DateField(null=True, blank=True)

    def clean(self):
        super().clean()
        if self.start and self.end and self.end <= self.start:
            raise ValidationError(
                "End time must follow start time. Split overnight shifts."
            )
        if self.weekday is not None and not 0 <= self.weekday <= 6:
            raise ValidationError("Invalid weekday.")
        if (
            self.effective_from
            and self.effective_to
            and self.effective_to < self.effective_from
        ):
            raise ValidationError("Effective end must follow the start date.")
        if (
            self.doctor_id
            and self.branch_id
            and not self.doctor.branches.filter(pk=self.branch_id).exists()
        ):
            raise ValidationError("Assign this doctor to the selected branch first.")

    def __str__(self):
        return f"{self.doctor} · {self.get_weekday_display()} {self.start:%H:%M}–{self.end:%H:%M}"


class Unavailability(Owned):
    doctor = models.ForeignKey(Doctor, on_delete=models.PROTECT, null=True, blank=True)
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, null=True, blank=True)
    start = models.DateTimeField()
    end = models.DateTimeField()
    reason = models.CharField(max_length=180)

    def clean(self):
        super().clean()
        if not self.doctor_id and not self.branch_id:
            raise ValidationError("Select a doctor or branch.")
        if self.start and self.end and self.end <= self.start:
            raise ValidationError("End must follow start.")

    def __str__(self):
        return self.reason


class Patient(Owned):
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True
    )
    number = models.CharField(max_length=30)
    name = models.CharField(max_length=140)
    birth_date = models.DateField(null=True, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    language = models.CharField(
        max_length=10,
        choices=[("en", "English"), ("ur", "Urdu"), ("roman", "Roman Urdu")],
        default="en",
    )
    channel = models.CharField(
        max_length=15,
        choices=[
            ("preview", "Local preview"),
            ("email", "Email"),
            ("whatsapp", "WhatsApp"),
        ],
        default="preview",
    )
    guardian = models.CharField(max_length=180, blank=True)
    emergency_contact = models.CharField(max_length=180, blank=True)
    appointment_consent = models.BooleanField(default=False)
    recall_consent = models.BooleanField(default=False)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "number"], name="patient_number_unique"
            )
        ]
        indexes = [
            models.Index(fields=["organisation", "name"]),
            models.Index(fields=["organisation", "phone"]),
        ]

    def __str__(self):
        return f"{self.name} · {self.number}"


class Consent(Owned):
    channel = models.CharField(max_length=15, default="preview")
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT)
    purpose = models.CharField(max_length=30)
    allowed = models.BooleanField()
    source = models.CharField(max_length=80)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True
    )


STATUSES = [
    ("requested", "Requested"),
    ("confirmed", "Confirmed"),
    ("checked_in", "Checked in"),
    ("in_consultation", "In consultation"),
    ("completed", "Completed"),
    ("cancelled", "Cancelled"),
    ("no_show", "No-show"),
]


class Appointment(Owned):
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT)
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT)
    doctor = models.ForeignKey(Doctor, on_delete=models.PROTECT)
    service = models.ForeignKey(Service, on_delete=models.PROTECT)
    room = models.ForeignKey(Room, on_delete=models.PROTECT, null=True, blank=True)
    start = models.DateTimeField()
    end = models.DateTimeField()
    blocked_start = models.DateTimeField()
    blocked_end = models.DateTimeField()
    fee = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUSES, default="confirmed")
    revision = models.PositiveIntegerField(default=1)
    source = models.CharField(max_length=20, default="staff")
    duration = models.PositiveIntegerField(default=30)
    buffer_before = models.PositiveIntegerField(default=0)
    buffer_after = models.PositiveIntegerField(default=0)
    service_name = models.CharField(max_length=120, blank=True)
    reason = models.CharField(max_length=250, blank=True)
    checked_in_at = models.DateTimeField(null=True)
    completed_at = models.DateTimeField(null=True)

    class Meta:
        indexes = [
            models.Index(fields=["organisation", "doctor", "start"]),
            models.Index(fields=["organisation", "branch", "start"]),
            models.Index(fields=["organisation", "status"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end__gt=models.F("start")),
                name="appointment_positive_duration",
            )
        ]

    def __str__(self):
        return f"{self.patient.name} · {self.doctor.name}"


class AppointmentEvent(Owned):
    appointment = models.ForeignKey(
        Appointment, on_delete=models.PROTECT, related_name="events"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True
    )
    action = models.CharField(max_length=40)
    detail = models.CharField(max_length=300, blank=True)


class ActionKey(Owned):
    key = models.CharField(max_length=100)
    fingerprint = models.CharField(max_length=64)
    result_id = models.BigIntegerField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "key"], name="action_key_unique"
            )
        ]


class Encounter(Owned):
    appointment = models.OneToOneField(Appointment, on_delete=models.PROTECT)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    body = models.TextField()
    signed_at = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if (
            self.pk
            and Encounter.objects.filter(pk=self.pk, signed_at__isnull=False).exists()
        ):
            raise ValidationError("Signed notes require an addendum.")
        super().save(*args, **kwargs)


class Addendum(Owned):
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="addenda"
    )
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    body = models.TextField()

    def save(self, *a, **kw):
        if self.pk:
            raise ValidationError("Addenda cannot be edited.")
        super().save(*a, **kw)


def private_path(instance, name):
    return f"{instance.organisation_id}/{uuid.uuid4().hex}{name[name.rfind('.') :].lower()}"


class Attachment(Owned):
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT)
    file = models.FileField(upload_to=private_path)
    name = models.CharField(max_length=150)
    content_type = models.CharField(max_length=60)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)


RECALL_STATES = [
    (x, x.title())
    for x in [
        "draft",
        "approved",
        "due",
        "contacted",
        "booked",
        "completed",
        "paused",
        "cancelled",
    ]
]


class Recall(Owned):
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT)
    doctor = models.ForeignKey(Doctor, on_delete=models.PROTECT)
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT)
    due = models.DateField()
    status = models.CharField(max_length=15, choices=RECALL_STATES, default="draft")
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+"
    )
    approved_at = models.DateTimeField(null=True)
    appointment = models.ForeignKey(
        Appointment, on_delete=models.PROTECT, null=True, blank=True
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    outcome = models.CharField(max_length=250, blank=True)
    contact_count = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.patient.name} · {self.due}"


class Knowledge(Owned):
    category = models.CharField(max_length=60, default="Administration")
    editor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True
    )
    question = models.CharField(max_length=220)
    keywords = models.CharField(max_length=250, blank=True)
    answer = models.TextField()
    language = models.CharField(
        max_length=10,
        choices=[("en", "English"), ("ur", "Urdu"), ("roman", "Roman Urdu")],
        default="en",
    )
    published = models.BooleanField(default=False)
    internal = models.BooleanField(default=False)
    revision = models.PositiveIntegerField(default=1)
    reviewed_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.question


class BotSession(Owned):
    token = models.UUIDField(default=uuid.uuid4, unique=True)
    browser_key = models.CharField(max_length=64)
    updated_at = models.DateTimeField(auto_now=True)


class BotMessage(Owned):
    session = models.ForeignKey(BotSession, on_delete=models.CASCADE)
    role = models.CharField(max_length=12)
    text = models.TextField()


class Handover(Owned):
    session = models.ForeignKey(BotSession, on_delete=models.CASCADE)
    contact = models.CharField(max_length=180, blank=True)
    reason = models.CharField(max_length=250)
    status = models.CharField(
        max_length=15,
        choices=[("open", "Open"), ("assigned", "Assigned"), ("closed", "Closed")],
        default="open",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True
    )

    def __str__(self):
        return self.reason


class Outbox(Owned):
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT)
    appointment = models.ForeignKey(
        Appointment, on_delete=models.PROTECT, null=True, blank=True
    )
    recall = models.ForeignKey(Recall, on_delete=models.PROTECT, null=True, blank=True)
    revision = models.PositiveIntegerField(default=0)
    purpose = models.CharField(max_length=20, default="appointment")
    key = models.CharField(max_length=160)
    body = models.CharField(max_length=600)
    channel = models.CharField(max_length=15)
    due = models.DateTimeField()
    status = models.CharField(max_length=20, default="pending")
    attempts = models.PositiveIntegerField(default=0)
    lease_at = models.DateTimeField(null=True)
    lease_token = models.UUIDField(null=True)
    error = models.CharField(max_length=250, blank=True)
    provider_id = models.CharField(max_length=150, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "key"], name="outbox_key_unique"
            )
        ]
        indexes = [models.Index(fields=["status", "due"])]


class DeliveryAttempt(Owned):
    message = models.ForeignKey(
        Outbox, on_delete=models.PROTECT, related_name="delivery_attempts"
    )
    state = models.CharField(max_length=25)
    detail = models.CharField(max_length=250, blank=True)


class WorkerState(models.Model):
    name = models.CharField(max_length=30, unique=True)
    last_seen = models.DateTimeField(default=timezone.now)


class Invoice(Owned):
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT)
    appointment = models.OneToOneField(Appointment, on_delete=models.PROTECT)
    number = models.CharField(max_length=30)
    description = models.CharField(max_length=180)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_rate = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "number"], name="invoice_number_unique"
            )
        ]

    def save(self, *a, **kw):
        if self.pk:
            raise ValidationError("Issued invoices cannot be edited.")
        super().save(*a, **kw)

    @property
    def paid(self):
        return self.entries.filter(kind="payment").aggregate(v=models.Sum("amount"))[
            "v"
        ] or Decimal("0")

    @property
    def refunded(self):
        return self.entries.filter(kind="refund").aggregate(v=models.Sum("amount"))[
            "v"
        ] or Decimal("0")

    @property
    def credited(self):
        return self.entries.filter(kind="credit").aggregate(v=models.Sum("amount"))[
            "v"
        ] or Decimal("0")

    @property
    def balance(self):
        return self.total - self.credited - self.paid + self.refunded

    def __str__(self):
        return self.number


class InvoiceLine(Owned):
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="lines")
    description = models.CharField(max_length=180)
    quantity = models.PositiveSmallIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)

    def save(self, *a, **kw):
        if self.pk:
            raise ValidationError("Invoice lines are immutable.")
        super().save(*a, **kw)


class ImportBatch(Owned):
    token = models.UUIDField(default=uuid.uuid4, unique=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    kind = models.CharField(max_length=20)
    rows = models.JSONField(default=list)
    expires = models.DateTimeField()
    committed = models.BooleanField(default=False)


class Payment(Owned):
    invoice = models.ForeignKey(
        Invoice, on_delete=models.PROTECT, related_name="entries"
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    kind = models.CharField(
        max_length=10,
        choices=[("payment", "Payment"), ("credit", "Credit"), ("refund", "Refund")],
    )
    method = models.CharField(max_length=50, default="Cash")
    reference = models.CharField(max_length=120, blank=True)
    reason = models.CharField(max_length=250, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    key = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "key"], name="payment_key_unique"
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gt=0), name="payment_positive"
            ),
        ]

    def save(self, *a, **kw):
        if self.pk:
            raise ValidationError("Payment entries are immutable.")
        super().save(*a, **kw)


class Audit(Owned):
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True
    )
    action = models.CharField(max_length=80)
    object_type = models.CharField(max_length=60)
    object_id = models.CharField(max_length=60)
    reason = models.CharField(max_length=250, blank=True)
    request_id = models.CharField(max_length=40, blank=True)

    def save(self, *a, **kw):
        if self.pk:
            raise ValidationError("Audit events are append-only.")
        super().save(*a, **kw)


class PatientLink(Owned):
    appointment = models.ForeignKey(Appointment, on_delete=models.PROTECT)
    token_hash = models.CharField(max_length=64, unique=True)
    expires = models.DateTimeField()
    used = models.BooleanField(default=False)
