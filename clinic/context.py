from .access import can, branches
from .models import Organisation

NAV = [
    ("Overview", "Dashboard", "/", "reports", "grid"),
    ("Operations", "Appointments", "/appointments/", "appointments", "calendar"),
    ("Operations", "Patients", "/patients/", "patients", "users"),
    ("Operations", "Recalls & follow-ups", "/recalls/", "recalls", "repeat"),
    ("Operations", "CareBot inbox", "/carebot/", "communications", "chat"),
    ("Operations", "Communications", "/communications/", "communications", "mail"),
    ("Finance", "Billing & receipts", "/billing/", "billing", "wallet"),
    ("Insights", "Reports", "/reports/", "reports", "chart"),
    (
        "Administration",
        "Doctors & schedules",
        "/directory/doctors/",
        "settings",
        "doctor",
    ),
    ("Administration", "Services", "/directory/services/", "settings", "layers"),
    (
        "Administration",
        "Branches & rooms",
        "/directory/branches/",
        "settings",
        "building",
    ),
    ("Administration", "Knowledge base", "/directory/knowledge/", "knowledge", "book"),
    ("Administration", "Team & access", "/team/", "staff", "shield"),
    ("Administration", "Audit history", "/audit/", "audit", "clock"),
    ("Administration", "Clinic settings", "/settings/", "settings", "settings"),
]


def navigation(request):
    m = getattr(request, "membership", None)
    return {
        "member": m,
        "org": m.organisation if m else None,
        "nav_items": [
            {"group": g, "title": t, "url": u, "icon": i}
            for g, t, u, c, i in NAV
            if can(m, c) or (u == "/" and m)
        ],
        "allowed_branches": branches(m) if m else [],
        "can_clinical": can(m, "clinical"),
        "can_bill": can(m, "billing"),
        "can_schedule": can(m, "appointments"),
        "can_patients": can(m, "patients"),
        "can_recalls": can(m, "recalls"),
        "is_owner": bool(m and m.role == "owner"),
        "clinic_memberships": request.user.membership_set.filter(
            active=True
        ).select_related("organisation")
        if request.user.is_authenticated
        else [],
    }
