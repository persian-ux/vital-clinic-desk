import uuid
from zoneinfo import ZoneInfo
from django.http import HttpResponseForbidden, HttpResponse
from django.shortcuts import redirect
from django.utils import timezone
from django.conf import settings
from .models import Membership, SecurityProfile
from .request_context import request_id


class ClinicMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.request_id = uuid.uuid4().hex
        if getattr(settings, "TRUST_PROXY", False) and request.META.get(
            "REMOTE_ADDR"
        ) in settings.TRUSTED_PROXY_IPS:
            import ipaddress

            try:
                request.META["REMOTE_ADDR"] = str(
                    ipaddress.ip_address(request.headers.get("X-Real-IP", ""))
                )
            except ValueError:
                pass
        context = request_id.set(request.request_id)
        request.membership = None
        response = None
        try:
            if not request.path.startswith("/static/"):
                from .security import throttle
                if request.method not in ("GET", "POST", "HEAD", "OPTIONS"):
                    response = HttpResponse("Method not allowed.", status=405)
                    response["Allow"] = "GET, POST, HEAD, OPTIONS"
                try:
                    if int(request.META.get("CONTENT_LENGTH") or 0) > 6 * 1024 * 1024:
                        response = HttpResponse("Request too large.", status=413)
                except ValueError:
                    response = HttpResponse("Invalid content length.", status=400)
                principal = ("user:" + str(request.user.pk)) if request.user.is_authenticated else ("ip:" + request.META.get("REMOTE_ADDR", ""))
                bucket, limit, seconds = "read", 300, 60
                if request.method == "POST":
                    bucket, limit = "write", 60
                if request.method == "POST" and ("/upload/" in request.path or request.path.startswith("/import/")):
                    bucket, limit, seconds = "upload", 10, 300
                elif "/export/" in request.path:
                    bucket, limit = "export", 20
                if response is None and not throttle("request:" + bucket + ":" + principal, limit, seconds):
                    response = HttpResponse("Too many requests.", status=429)
                    response["Retry-After"] = str(seconds)
            if request.user.is_authenticated:
                qs = Membership.objects.filter(
                    user=request.user, active=True
                ).select_related("organisation", "user")
                request.membership = (
                    qs.filter(
                        organisation_id=request.session.get("organisation_id")
                    ).first()
                    or qs.order_by("id").first()
                )
                if request.membership:
                    timezone.activate(
                        ZoneInfo(request.membership.organisation.timezone)
                    )
                    if (
                        request.membership.organisation.status == "suspended"
                        and request.path
                        not in ("/logout/", "/choose-clinic/", "/security/")
                        and not (
                            request.user.is_superuser and request.path == "/platform/"
                        )
                    ):
                        response = HttpResponseForbidden(
                            "Clinic access suspended. Contact your administrator."
                        )
                safe = (
                    "/security/",
                    "/logout/",
                    "/static/",
                    "/login/",
                    "/mfa/",
                    "/password-reset/",
                )
                privileged = settings.MFA_REQUIRED_ALL or request.user.is_superuser or (
                    request.membership and request.membership.role == "owner"
                )
                profile = SecurityProfile.objects.filter(user=request.user).first()
                if profile and profile.secret:
                    from .security import mfa_stamp
                    import secrets
                    if not secrets.compare_digest(request.session.get("mfa_stamp", ""), mfa_stamp(profile.secret)):
                        # A session authenticated before MFA enrolment/reset must reauthenticate.
                        from django.contrib.auth import logout
                        logout(request)
                        response = redirect("/login/")
                if (
                    response is None
                    and settings.MFA_REQUIRED
                    and privileged
                    and not request.path.startswith(safe)
                ):
                    if (
                        not SecurityProfile.objects.filter(user=request.user)
                        .exclude(secret="")
                        .exists()
                    ):
                        response = redirect("/security/")
            response = response if response is not None else self.get_response(request)
        finally:
            timezone.deactivate()
            request_id.reset(context)
        if not request.path.startswith("/static/"):
            response["Cache-Control"] = "no-store, private, max-age=0"
            response["Pragma"] = "no-cache"
        response["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'"
        )
        response["Referrer-Policy"] = "same-origin"
        response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response["X-Request-ID"] = request.request_id
        return response
