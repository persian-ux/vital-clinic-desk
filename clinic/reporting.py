"""Shared, permission-scoped report datasets for screen and exports."""

from datetime import date, datetime, timedelta
from decimal import Decimal
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count
from . import models as M, services as S
from .access import scope, can


def date_filter(request, query, field, dates=False):
    for name, lookup in [("from", "gte"), ("to", "lte" if dates else "lt")]:
        text = request.GET.get(name)
        if text:
            try:
                day = date.fromisoformat(text)
                if not dates:
                    if name == "to":
                        day += timedelta(days=1)
                    day = S.local_instant(
                        datetime.combine(day, datetime.min.time()),
                        request.membership.organisation.timezone,
                    )
                query = query.filter(**{field + "__" + lookup: day})
            except (ValueError, ValidationError):
                pass
    return query


def dataset(request):
    m = request.membership
    kind = request.GET.get("kind", "appointments")
    rows = []
    summary = []
    groupings = []
    if kind not in ["appointments", "recalls", "communications", "finance"]:
        kind = "appointments"
    if kind == "appointments":
        from .views import filtered

        q = (
            filtered(request, scope(m, M.Appointment))
            .select_related("doctor", "branch", "service", "patient")
            .order_by("start")
        )
        headers = [
            "Appointment",
            "Start UTC",
            "Branch",
            "Doctor",
            "Service",
            "Status",
        ] + (["Patient record"] if can(m, "patients") else [])
        count = q.count()
        counts = dict(q.order_by().values_list("status").annotate(n=Count("pk")))
        denominator = counts.get("completed", 0) + counts.get("no_show", 0)
        summary = [
            ("Visits in selection", count),
            (
                "No-show rate",
                f"{100 * counts.get('no_show', 0) / denominator:.1f}%"
                if denominator
                else "No completed cohort",
            ),
            ("No-show denominator", denominator),
            ("Cancelled visits", counts.get("cancelled", 0)),
        ]
        for field, label in [
            ("doctor__name", "Clinician"),
            ("branch__name", "Branch"),
            ("service_name", "Service"),
            ("status", "State"),
        ]:
            groupings.append(
                {
                    "title": label,
                    "rows": q.order_by()
                    .values(field)
                    .annotate(total=Count("pk"))
                    .values_list(field, "total"),
                }
            )
        for a in q[:2000]:
            rows.append(
                [
                    a.pk,
                    a.start.isoformat(),
                    a.branch.name,
                    a.doctor.name,
                    a.service_name or a.service.name,
                    a.status,
                ]
                + ([a.patient.number] if can(m, "patients") else [])
            )
        rule = "Date = appointment start in clinic timezone. No-show rate = no-shows / (completed + no-shows). Cancelled and pending visits are excluded from that denominator. Table timestamps are UTC."
    elif kind == "recalls":
        q = date_filter(request, scope(m, M.Recall), "due", True)
        if request.GET.get("branch", "").isdigit():
            q = q.filter(branch_id=request.GET["branch"])
        q = q.select_related("doctor", "branch", "patient")
        count = q.count()
        approved = q.filter(approved_at__isnull=False).count()
        converted = q.filter(status__in=["booked", "completed"]).count()
        headers = [
            "Recall",
            "Due date",
            "Branch",
            "Clinician",
            "State",
            "Contact count",
        ]
        rows = [
            [
                r.pk,
                r.due.isoformat(),
                r.branch.name,
                r.doctor.name,
                r.status,
                r.contact_count,
            ]
            for r in q.order_by("due")[:2000]
        ]
        summary = [
            ("Plans in selection", count),
            ("Approved plans", approved),
            ("Booked or completed", converted),
            (
                "Recall conversion",
                f"{100 * converted / approved:.1f}%"
                if approved
                else "No approved cohort",
            ),
        ]
        rule = "Date = clinician-entered recall due date. Conversion = currently booked or completed plans / approved plans in the same due-date cohort. Paused/cancelled plans retain their approval history."
    elif kind == "communications":
        q = date_filter(request, scope(m, M.Outbox), "due")
        if request.GET.get("branch", "").isdigit():
            from django.db.models import Q

            q = q.filter(
                Q(appointment__branch_id=request.GET["branch"])
                | Q(recall__branch_id=request.GET["branch"])
            )
        count = q.count()
        headers = ["Message", "Due UTC", "Channel", "Purpose", "State", "Attempts"]
        rows = [
            [o.pk, o.due.isoformat(), o.channel, o.purpose, o.status, o.attempts]
            for o in q.order_by("-due")[:2000]
        ]
        summary = [
            ("Messages", count),
            ("Preview only", q.filter(status="preview").count()),
            (
                "Provider acknowledged",
                q.filter(status__in=["accepted", "sent", "delivered", "read"]).count(),
            ),
            (
                "Needs review",
                q.filter(status__in=["failed", "uncertain", "unconfigured"]).count(),
            ),
        ]
        rule = "Date = message due time in clinic timezone. Preview means not sent. Provider acknowledgement is not proof of delivery. No patient message content is exported."
    else:
        if not can(m, "billing"):
            raise PermissionDenied("Financial reports need the billing permission.")
        q = date_filter(request, scope(m, M.Invoice), "created_at")
        if request.GET.get("branch", "").isdigit():
            q = q.filter(appointment__branch_id=request.GET["branch"])
        count = q.count()
        headers = [
            "Invoice",
            "Issued UTC",
            "Total",
            "Credits",
            "Payments",
            "Refunds",
            "Outstanding",
        ]
        invoiced = credited = paid = refunded = balance = Decimal("0")
        for i in q.order_by("created_at"):
            credit, payment, refund = i.credited, i.paid, i.refunded
            outstanding = i.total - credit - payment + refund
            invoiced += i.total
            credited += credit
            paid += payment
            refunded += refund
            balance += outstanding
            if len(rows) < 2000:
                rows.append(
                    [
                        i.number,
                        i.created_at.isoformat(),
                        i.total,
                        credit,
                        payment,
                        refund,
                        outstanding,
                    ]
                )
        summary = [
            ("Invoiced", invoiced),
            ("Net cash recorded", paid - refunded),
            ("Credit notes", credited),
            ("Outstanding / overpaid", balance),
        ]
        rule = "Date = invoice issue time. Settlement figures include every payment, credit and refund recorded to date against these invoices. Net cash = payments - refunds; balance = total - credits - payments + refunds. Values use the clinic currency; payment methods are manually recorded."
    return {
        "kind": kind,
        "headers": headers,
        "rows": rows,
        "count": count,
        "summary": summary,
        "groupings": groupings,
        "rule": rule,
        "truncated": count > 2000,
    }
