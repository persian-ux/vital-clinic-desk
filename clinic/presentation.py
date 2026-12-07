"""Versioned, allow-listed presentation API. Never serializes model __dict__ or HTML.

The same authenticated Django views and services serve the React frontend and
legacy operator diagnostics. Authorization runs before this representation layer.
"""
from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.core.paginator import Page
from django.db.models import QuerySet
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import render as html_render
from django.utils import timezone
from django.utils.html import strip_tags
from django.utils.functional import Promise
from . import models as M
from .context import navigation

MEDIA_TYPE = "application/vnd.vital.page+json"


def wants_json(request):
    return MEDIA_TYPE in request.headers.get("Accept", "")


def fields(obj, *names):
    return {name: serialize(getattr(obj, name)) for name in names}


def identity(obj):
    return None if obj is None else fields(obj, "pk", "name")


def patient_identity(obj):
    return fields(obj, "pk", "name", "number")


def appointment(obj):
    return {
        **fields(obj, "pk", "start", "end", "status", "revision", "fee", "service_name", "reason"),
        "patient": patient_identity(obj.patient), "doctor": identity(obj.doctor),
        "branch": fields(obj.branch, "pk", "name", "timezone"),
        "service": identity(obj.service), "room": identity(obj.room),
        "status_label": obj.get_status_display(),
    }


def form_schema(form):
    result = []
    for bound in form:
        field, widget = bound.field, bound.field.widget
        kind = ("textarea" if isinstance(widget, forms.Textarea) else
                "select" if isinstance(widget, forms.Select) else
                widget.attrs.get("type", getattr(widget, "input_type", "text")))
        value = bound.value()
        # Passwords and uploaded bytes must never be echoed to the browser.
        if isinstance(widget, (forms.PasswordInput, forms.FileInput)):
            value = ""
        elif isinstance(widget, forms.CheckboxInput):
            value = bool(value)
        else:
            value = widget.format_value(value)
        choices = []
        if isinstance(widget, forms.Select):
            for choice_value, label in field.choices:
                if isinstance(label, (list, tuple)):
                    choices.extend({"value": str(v), "label": str(t), "group": str(choice_value)} for v, t in label)
                else:
                    choices.append({"value": str(choice_value), "label": str(label)})
        attrs = {k: v for k, v in widget.attrs.items() if k in (
            "min", "max", "step", "rows", "cols", "pattern", "placeholder", "accept", "autocomplete")}
        if getattr(field, "max_length", None):
            attrs["maxLength"] = field.max_length
        if getattr(field, "min_length", None):
            attrs["minLength"] = field.min_length
        result.append({"name": bound.html_name, "id": bound.auto_id, "label": str(bound.label),
            "type": kind, "value": serialize(value), "required": field.required,
            "disabled": field.disabled, "multiple": isinstance(widget, forms.SelectMultiple),
            "help": strip_tags(str(field.help_text)), "errors": [str(e) for e in bound.errors],
            "choices": choices, "attrs": attrs})
    return {"fields": result, "errors": [str(e) for e in form.non_field_errors()]}


def serialize(value):
    if isinstance(value, Promise):
        return str(value)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, datetime):
        return timezone.localtime(value).isoformat() if timezone.is_aware(value) else value.isoformat()
    if isinstance(value, (date, time)):
        return value.isoformat()
    if isinstance(value, (Decimal, UUID)):
        return str(value)
    if isinstance(value, forms.BaseForm):
        return form_schema(value)
    if isinstance(value, Page):
        return {"items": serialize(list(value)), "number": value.number,
                "pages": value.paginator.num_pages, "count": value.paginator.count,
                "previous": value.previous_page_number() if value.has_previous() else None,
                "next": value.next_page_number() if value.has_next() else None}
    if isinstance(value, (list, tuple, set, QuerySet)):
        return [serialize(v) for v in value]
    if isinstance(value, dict):
        return {str(k): serialize(v) for k, v in value.items() if k != "form"} if "good" in value else {str(k): serialize(v) for k,v in value.items()}
    if isinstance(value, get_user_model()):
        return fields(value, "pk", "username", "first_name")
    if isinstance(value, M.Patient):
        return patient_identity(value)
    if isinstance(value, M.Appointment):
        return appointment(value)
    if isinstance(value, M.Organisation):
        return fields(value, "pk", "name", "slug", "timezone", "currency", "address", "phone", "email", "status", "writable", "is_demo")
    if isinstance(value, M.Membership):
        return {**fields(value, "pk", "role", "active", "clinical_access", "user"),
                "role_label": value.get_role_display(), "organisation": fields(value.organisation, "pk", "name")}
    if isinstance(value, M.Branch):
        return fields(value, "pk", "name", "timezone")
    if isinstance(value, (M.Doctor, M.Room, M.Service)):
        return identity(value)
    if isinstance(value, M.SecurityProfile):
        return {"enabled": bool(value.secret)}
    if isinstance(value, M.Encounter):
        return {**fields(value, "pk", "body", "signed_at"), "addenda": serialize(list(value.addenda.select_related("author").all()))}
    if isinstance(value, M.Addendum):
        return fields(value, "pk", "body", "created_at", "author")
    if isinstance(value, M.AppointmentEvent):
        return fields(value, "pk", "action", "detail", "created_at", "actor")
    if isinstance(value, M.Attachment):
        return fields(value, "pk", "name", "content_type")
    if isinstance(value, M.Recall):
        return {**fields(value, "pk", "patient", "doctor", "branch", "due", "status", "approved_by", "owner", "contact_count", "outcome", "appointment_id"),
                "status_label": value.get_status_display(), "recall_consent": value.patient.recall_consent}
    if isinstance(value, M.Invoice):
        return fields(value, "pk", "number", "patient", "description", "subtotal", "discount", "tax_rate", "total", "paid", "credited", "refunded", "balance")
    if isinstance(value, M.Payment):
        return {**fields(value, "pk", "created_at", "amount", "method", "reference", "reason"), "kind_label": value.get_kind_display()}
    if isinstance(value, M.Outbox):
        return fields(value, "pk", "patient", "status", "channel", "due", "body", "error")
    if isinstance(value, M.DeliveryAttempt):
        return fields(value, "pk", "created_at", "state", "detail")
    if isinstance(value, M.Handover):
        return {**fields(value, "pk", "status", "reason", "contact", "owner", "created_at"),
                "messages": [fields(m, "role", "text") for m in value.session.botmessage_set.order_by("pk")[:200]]}
    if isinstance(value, M.ImportBatch):
        return fields(value, "token")
    # Fail closed when a new model is added. New fields require an explicit review.
    raise TypeError(f"No presentation serializer for {type(value).__name__}")


PUBLIC_TEMPLATES = {"login", "mfa", "booking", "booking_success", "manage_link", "registration/password_reset", "registration/password_reset_done", "registration/password_reset_confirm", "registration/password_reset_complete"}


def page_response(request, template, context=None, status=200):
    template = template.removesuffix(".html")
    context = dict(context or {})
    # Unused notes are not part of the patient screen's API contract.
    context.pop("notes", None)
    if template == "patient_detail":
        patient = context["patient"]
        context["patient"] = {**patient_identity(patient), **fields(patient, "birth_date", "phone", "email", "guardian", "active", "appointment_consent", "recall_consent"),
                              "language_label": patient.get_language_display(), "channel_label": patient.get_channel_display()}
    if template == "manage_link":
        a = context["a"]
        # A bearer link grants only appointment management, never patient demographics.
        context["a"] = {**fields(a, "pk", "start"), "service": identity(a.service), "doctor": identity(a.doctor), "branch": fields(a.branch, "name", "timezone")}
    if template.startswith("registration/"):
        context = {k:v for k,v in context.items() if k in ("form", "validlink", "title")}
    public = template in PUBLIC_TEMPLATES
    shared = {} if public else navigation(request)
    user = request.user
    if not public:
        shared["user"] = {**serialize(user), "is_superuser": user.is_superuser} if user.is_authenticated else None
    payload = {"version": 1, "template": template, "layout": "public" if public else "workspace",
               "path": request.path, "query": request.GET.dict(), "csrf_token": get_token(request),
               "context": serialize({**shared, **context}),
               "messages": [{"text": str(m), "tags": m.tags} for m in get_messages(request)]}
    response = JsonResponse(payload, status=status)
    response["Cache-Control"] = "no-store, private"
    return response


def render(request, template_name, context=None, *args, **kwargs):
    if wants_json(request):
        return page_response(request, template_name, context, kwargs.get("status", 200))
    return html_render(request, template_name, context, *args, **kwargs)


class PresentationMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def process_template_response(self, request, response):
        if wants_json(request):
            name = response.template_name
            if isinstance(name, (list, tuple)):
                name = name[0]
            # TemplateResponse rendering hooks expect a renderable response.
            from django.template.response import SimpleTemplateResponse
            payload = page_response(request, name, response.context_data, response.status_code)
            response.content = payload.content
            response["Content-Type"] = "application/json"
            response._is_rendered = True
        return response

    def __call__(self, request):
        response = self.get_response(request)
        if not wants_json(request) or getattr(response, "streaming", False):
            return response
        if 300 <= response.status_code < 400 and response.get("Location"):
            result = JsonResponse({"redirect": response["Location"]})
            for k, v in response.items():
                if k.lower() not in ("location", "content-type", "content-length"):
                    result[k] = v
            result.cookies = response.cookies
            return result
        if response.status_code >= 400 and "application/json" not in response.get("Content-Type", ""):
            labels = {400: "The request is invalid.", 403: "Access denied or security token expired. Reload and try again.", 404: "This record is unavailable.", 405: "This action is not allowed.", 413: "The upload is too large.", 429: "Too many requests. Please try again later."}
            result = JsonResponse({"error": labels.get(response.status_code, "The server could not complete this request."), "request_id": getattr(request, "request_id", "")}, status=response.status_code)
            for k,v in response.items():
                if k.lower() not in ("content-type", "content-length"):
                    result[k] = v
            result.cookies = response.cookies
            return result
        return response
