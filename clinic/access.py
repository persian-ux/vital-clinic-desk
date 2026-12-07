from django.core.exceptions import PermissionDenied
from django.db.models import Q
from . import models as M

PERMISSIONS = {
    "owner": {
        "appointments",
        "patients",
        "billing",
        "reports",
        "settings",
        "staff",
        "knowledge",
        "recalls",
        "communications",
        "audit",
    },
    "doctor": {
        "appointments",
        "patients",
        "clinical",
        "recalls",
        "communications",
        "reports",
    },
    "reception": {"appointments", "patients", "recalls", "communications"},
    "nurse": {"appointments", "patients", "recalls"},
    "cashier": {"billing", "reports"},
    "viewer": {"reports"},
}


def can(m, cap):
    return bool(
        m
        and m.active
        and m.user.is_active
        and (
            cap in PERMISSIONS.get(m.role, set())
            or (cap == "clinical" and m.clinical_access)
        )
    )


def branches(m):
    return (
        M.Branch.objects.filter(organisation=m.organisation)
        if m.role == "owner"
        else m.branches.filter(organisation=m.organisation)
    )


def require(m, cap, write=False, branch=None, doctor=None):
    if write and m:
        fresh = (
            M.Membership.objects.select_related("user", "organisation")
            .filter(
                pk=m.pk, user=m.user, organisation_id=m.organisation_id, active=True
            )
            .first()
        )
        if not fresh:
            raise PermissionDenied("This membership is no longer active.")
        m = fresh
    if not can(m, cap) or m.organisation.status == "suspended":
        raise PermissionDenied("Your role cannot perform this action.")
    if write and not m.organisation.writable:
        raise PermissionDenied(
            "This clinic is read only. Contact the clinic administrator."
        )
    if branch is not None and not branches(m).filter(pk=branch.pk).exists():
        raise PermissionDenied("Branch access is not permitted.")
    if doctor is not None and m.role == "doctor" and doctor.user_id != m.user_id:
        raise PermissionDenied("This clinician is not assigned to you.")


def scope(m, model):
    q = model.objects.filter(organisation=m.organisation)
    if any(f.name == "branch" for f in model._meta.fields):
        q = q.filter(branch__in=branches(m))
    if model in (M.Appointment, M.Recall, M.WorkingHours) and m.role == "doctor":
        q = q.filter(doctor__user=m.user)
    if model == M.Doctor:
        q = q.filter(branches__in=branches(m))
        if m.role == "doctor":
            q = q.filter(user=m.user)
    if model in (M.Invoice, M.PatientLink):
        q = q.filter(appointment__in=scope(m, M.Appointment))
    if model in (M.Encounter,):
        q = q.filter(appointment__in=scope(m, M.Appointment))
    if model == M.Payment:
        q = q.filter(invoice__in=scope(m, M.Invoice))
    if model == M.Patient and m.role in ("doctor", "nurse", "cashier"):
        q = q.filter(Q(appointment__in=scope(m, M.Appointment)) | Q(created_by=m.user))
    if model == M.Attachment:
        q = q.filter(patient__in=scope(m, M.Patient))
    if model == M.Outbox and m.role != "owner":
        q = q.filter(
            Q(appointment__in=scope(m, M.Appointment))
            | Q(recall__in=scope(m, M.Recall))
        )
    if model == M.Handover and m.role not in ("owner", "reception"):
        q = q.none()
    return q.distinct()
