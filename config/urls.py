from django.urls import path
from django.contrib.auth import views as auth_views
from django.http import FileResponse
from django.conf import settings
from clinic import views as v, public as p, imports as imp

urlpatterns = [
    path("import/<str:kind>/", imp.import_data),
    path("login/", v.sign_in, name="login"),
    path("logout/", v.sign_out, name="logout"),
    path("mfa/", v.mfa_login),
    path("security/", v.security),
    path("choose-clinic/", v.choose_clinic),
    path(
        "password-reset/", v.ThrottledPasswordResetView.as_view(), name="password_reset"
    ),
    path(
        "password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="registration/password_reset_done.html"
        ),
        name="password_reset_done",
    ),
    path(
        "reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="registration/password_reset_confirm.html"
        ),
        name="password_reset_confirm",
    ),
    path(
        "reset/done/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="registration/password_reset_complete.html"
        ),
        name="password_reset_complete",
    ),
    path("", v.dashboard, name="dashboard"),
    path("appointments/", v.appointments),
    path("calendar/", v.calendar),
    path("appointments/new/", v.appointment_new),
    path("appointments/<int:pk>/", v.appointment_detail, name="appointment_detail"),
    path("appointments/<int:pk>/reschedule/", v.appointment_reschedule),
    path("appointments/<int:pk>/note/", v.encounter),
    path("appointments/<int:pk>/invoice/", v.invoice_issue),
    path("appointments/<int:pk>/pdf/", v.appointment_pdf),
    path("appointments/<int:pk>/link/", p.issue_link),
    path("api/slots/", v.slots_api),
    path("patients/", v.patients),
    path("patients/export/", v.patient_export),
    path("patients/new/", v.patient_edit),
    path("patients/<int:pk>/", v.patient_detail, name="patient_detail"),
    path("patients/<int:pk>/edit/", v.patient_edit),
    path("patients/<int:pk>/upload/", v.attachment_upload),
    path("files/<int:pk>/", v.attachment_download),
    path("recalls/", v.recalls),
    path("recalls/new/", v.recall_new),
    path("recalls/<int:pk>/", v.recall_detail, name="recall_detail"),
    path("directory/<str:kind>/", v.directory),
    path("directory/<str:kind>/new/", v.directory),
    path("directory/<str:kind>/<int:pk>/", v.directory),
    path("billing/", v.billing),
    path("billing/<int:pk>/", v.invoice_detail, name="invoice_detail"),
    path("billing/<int:pk>/pdf/", v.invoice_pdf),
    path("communications/", v.communications),
    path(
        "communications/<int:pk>/", v.communication_detail, name="communication_detail"
    ),
    path("carebot/", v.carebot_inbox),
    path("reports/", v.reports),
    path("reports/export/", v.report_export),
    path("team/<int:pk>/", v.staff_access),
    path("team/", v.team),
    path("audit/", v.audit_log),
    path("settings/", v.clinic_settings),
    path("help/", v.help_page),
    path("platform/", v.platform),
    path("book/<slug:slug>/", p.booking),
    path("book/<slug:slug>/slots/", p.public_slots),
    path("book/<slug:slug>/chat/", p.chat),
    path("manage/<str:token>/", p.manage_link),
    path("webhooks/whatsapp/", p.whatsapp_webhook),
    path(
        "sw.js",
        lambda request: FileResponse(
            open(settings.BASE_DIR / "static" / "sw.js", "rb"),
            content_type="application/javascript",
        ),
    ),
]
