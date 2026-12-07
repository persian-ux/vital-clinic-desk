from decimal import Decimal
from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from . import models as M
from .access import scope, branches

DATE = forms.DateInput(attrs={"type": "date"})
DATETIME = forms.TextInput(attrs={"type": "datetime-local"})
TIME = forms.TimeInput(attrs={"type": "time"})


class PatientForm(forms.ModelForm):
    class Meta:
        model = M.Patient
        fields = [
            "name",
            "birth_date",
            "phone",
            "email",
            "address",
            "language",
            "channel",
            "guardian",
            "emergency_contact",
            "appointment_consent",
            "recall_consent",
            "active",
        ]
        widgets = {"birth_date": DATE, "address": forms.Textarea(attrs={"rows": 2})}

    def clean_phone(self):
        import re

        value = re.sub(r"[ ()-]", "", self.cleaned_data["phone"])
        if value.startswith("03"):
            value = "+92" + value[1:]
        if value and not re.fullmatch(r"\+?[0-9]{7,15}", value):
            raise ValidationError("Enter a valid phone number including country code.")
        return value

    def clean_birth_date(self):
        from django.utils import timezone

        value = self.cleaned_data["birth_date"]
        if value and value > timezone.localdate():
            raise ValidationError("Date of birth cannot be in the future.")
        return value


class AppointmentForm(forms.Form):
    patient = forms.ModelChoiceField(queryset=M.Patient.objects.none())
    branch = forms.ModelChoiceField(queryset=M.Branch.objects.none())
    doctor = forms.ModelChoiceField(queryset=M.Doctor.objects.none())
    service = forms.ModelChoiceField(queryset=M.Service.objects.none())
    room = forms.ModelChoiceField(queryset=M.Room.objects.none(), required=False)
    start = forms.CharField(widget=DATETIME, label="Start time (branch local time)")
    key = forms.CharField(widget=forms.HiddenInput())
    revision = forms.IntegerField(widget=forms.HiddenInput(), required=False)

    def __init__(self, *args, member=None, org=None, reschedule=False, **kwargs):
        super().__init__(*args, **kwargs)
        if member:
            for field, model in [
                ("patient", M.Patient),
                ("branch", M.Branch),
                ("doctor", M.Doctor),
                ("service", M.Service),
                ("room", M.Room),
            ]:
                self.fields[field].queryset = scope(member, model).filter(active=True)
        else:
            for field, model in [
                ("branch", M.Branch),
                ("doctor", M.Doctor),
                ("service", M.Service),
                ("room", M.Room),
            ]:
                self.fields[field].queryset = model.objects.filter(
                    organisation=org, active=True
                )
            self.fields.pop("patient")
            self.fields.pop("room")
        if reschedule:
            self.fields.pop("patient")
            self.fields.pop("service")


class PublicPatientForm(forms.Form):
    name = forms.CharField(max_length=140, label="Patient name")
    phone = forms.CharField(max_length=30)
    email = forms.EmailField(required=False)
    consent = forms.BooleanField(
        required=True, label="The clinic may contact me about this appointment request."
    )
    website = forms.CharField(required=False, widget=forms.HiddenInput())

    def clean_phone(self):
        f = PatientForm(
            {
                "name": "Contact",
                "phone": self.cleaned_data["phone"],
                "language": "en",
                "channel": "preview",
                "active": True,
            }
        )
        f.is_valid()
        if "phone" in f.errors:
            raise ValidationError(f.errors["phone"])
        return f.cleaned_data["phone"]


class RecallForm(forms.ModelForm):
    class Meta:
        model = M.Recall
        fields = ["patient", "doctor", "branch", "due"]
        widgets = {"due": DATE}

    def __init__(self, *args, member, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.organisation = member.organisation
        for field, model in [
            ("patient", M.Patient),
            ("doctor", M.Doctor),
            ("branch", M.Branch),
        ]:
            self.fields[field].queryset = scope(member, model)


class NoteForm(forms.Form):
    body = forms.CharField(widget=forms.Textarea(attrs={"rows": 7}), max_length=20000)
    sign = forms.BooleanField(
        required=False,
        label="Finalise and sign this note (corrections require an addendum)",
    )


class PaymentForm(forms.Form):
    amount = forms.DecimalField(
        min_value=Decimal(".01"), max_digits=12, decimal_places=2
    )
    kind = forms.ChoiceField(
        choices=[
            ("payment", "Payment"),
            ("credit", "Credit note"),
            ("refund", "Refund"),
        ]
    )
    method = forms.CharField(
        max_length=50,
        initial="Cash",
        help_text="Manually recorded: Cash, Bank Transfer, Easypaisa, JazzCash or another method.",
    )
    reference = forms.CharField(max_length=120, required=False)
    reason = forms.CharField(max_length=250, required=False)
    key = forms.CharField(widget=forms.HiddenInput(), max_length=90)


class InvoiceForm(forms.Form):
    discount = forms.DecimalField(
        min_value=0, max_digits=12, decimal_places=2, initial=0
    )
    tax_rate = forms.DecimalField(
        min_value=0, max_value=100, max_digits=6, decimal_places=2, initial=0
    )


class AttachmentForm(forms.Form):
    file = forms.FileField()

    def clean_file(self):
        from .uploads import validate_attachment
        return validate_attachment(self.cleaned_data["file"])


class StaffForm(forms.Form):
    username = forms.CharField(max_length=150)
    name = forms.CharField(max_length=150)
    email = forms.EmailField(required=False)
    role = forms.ChoiceField(choices=M.ROLES)
    branches = forms.ModelMultipleChoiceField(
        queryset=M.Branch.objects.none(), required=False
    )
    clinical_access = forms.BooleanField(
        required=False,
        help_text="Explicitly grant access to clinical notes; use sparingly.",
    )
    password = forms.CharField(
        widget=forms.PasswordInput,
        help_text="Use a unique password of at least 12 characters. Share it through a secure channel.",
    )

    def __init__(self, *args, member, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["branches"].queryset = branches(member)

    def clean_password(self):
        from django.contrib.auth.password_validation import validate_password

        value = self.cleaned_data["password"]
        validate_password(value)
        return value

    def clean_username(self):
        value = self.cleaned_data["username"]
        if get_user_model().objects.filter(username=value).exists():
            raise ValidationError("Choose another username.")
        return value


DIRECTORIES = {
    "branches": (
        M.Branch,
        ["name", "address", "phone", "timezone", "active"],
        "Branches",
    ),
    "services": (
        M.Service,
        ["name", "duration", "buffer_before", "buffer_after", "fee", "active"],
        "Services",
    ),
    "doctors": (
        M.Doctor,
        ["name", "specialty", "user", "branches", "services", "active"],
        "Doctors",
    ),
    "rooms": (M.Room, ["name", "branch", "active"], "Rooms"),
    "hours": (
        M.WorkingHours,
        [
            "doctor",
            "branch",
            "weekday",
            "start",
            "end",
            "effective_from",
            "effective_to",
        ],
        "Working hours",
    ),
    "leave": (
        M.Unavailability,
        ["doctor", "branch", "start", "end", "reason"],
        "Leave & closures",
    ),
    "knowledge": (
        M.Knowledge,
        [
            "category",
            "question",
            "keywords",
            "answer",
            "language",
            "published",
            "internal",
        ],
        "Knowledge base",
    ),
}


def directory_form(kind, member, *args, **kwargs):
    model, fields, title = DIRECTORIES[kind]
    Form = forms.modelform_factory(
        model,
        fields=fields,
        widgets={
            "address": forms.Textarea(attrs={"rows": 2}),
            "answer": forms.Textarea(attrs={"rows": 5}),
            "effective_from": DATE,
            "effective_to": DATE,
            "start": TIME if kind == "hours" else DATETIME,
            "end": TIME if kind == "hours" else DATETIME,
        },
    )
    f = Form(*args, **kwargs)
    f.instance.organisation = member.organisation
    for name, field in f.fields.items():
        if hasattr(field, "queryset"):
            if field.queryset.model == get_user_model():
                field.queryset = (
                    get_user_model()
                    .objects.filter(
                        membership__organisation=member.organisation,
                        membership__active=True,
                    )
                    .distinct()
                )
            else:
                field.queryset = scope(member, field.queryset.model)
    return f


class SettingsForm(forms.ModelForm):
    class Meta:
        model = M.Organisation
        fields = [
            "name",
            "address",
            "phone",
            "email",
            "timezone",
            "currency",
            "booking_horizon",
            "minimum_notice",
            "slot_increment",
            "no_show_grace",
            "self_service_cutoff",
            "reminders",
            "quiet_start",
            "quiet_end",
            "public_booking",
            "bot_live",
            "emergency_notice",
        ]
        widgets = {
            "address": forms.Textarea(attrs={"rows": 2}),
            "emergency_notice": forms.Textarea(attrs={"rows": 3}),
        }

    def clean_reminders(self):
        v = self.cleaned_data["reminders"]
        if (
            not isinstance(v, list)
            or len(v) > 4
            or any(type(i) != int or not 1 <= i <= 10080 for i in v)
        ):
            raise ValidationError(
                "Enter at most 4 minute offsets, for example [1440, 120]."
            )
        return sorted(set(v), reverse=True)

    def clean(self):
        d = super().clean()
        if not 5 <= d.get("slot_increment", 15) <= 60:
            raise ValidationError("Slot increment must be between 5 and 60 minutes.")
        if not 1 <= d.get("booking_horizon", 90) <= 365:
            raise ValidationError("Booking horizon must be between 1 and 365 days.")
        if any(d.get(k, 0) > 23 for k in ["quiet_start", "quiet_end"]):
            raise ValidationError("Quiet-hour values must be between 0 and 23.")
        return d
