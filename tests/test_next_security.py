"""Migration contracts and adversarial regressions against the real MySQL backend."""
import io, json, time, uuid, zipfile
from pathlib import Path
from unittest.mock import patch
import pyotp
from PIL import Image
from pypdf import PdfWriter
from django.test import TestCase, Client, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from django.contrib.auth.hashers import make_password
from django.utils import timezone
from clinic import models as M, services as S
from clinic.forms import AttachmentForm
from clinic.imports import parse_upload
from clinic.security import encrypt, mfa_stamp
from .test_workflows import Fixtures, FAST

JSON = {"HTTP_ACCEPT": "application/vnd.vital.page+json"}
PASSWORD = "Testing-only-unique-pass99!"

@override_settings(**FAST)
class NextContracts(Fixtures, TestCase):
    def get(self, path):
        return self.client.get(path, **JSON)

    def test_all_workspace_screens_have_json_contracts(self):
        for path in ["/", "/appointments/", "/calendar/?view=week", "/patients/", "/patients/new/", "/appointments/new/", "/recalls/", "/recalls/new/", "/billing/", "/carebot/", "/communications/", "/reports/", "/team/", "/settings/", "/security/", "/help/", "/audit/", "/import/patients/", "/directory/hours/new/", "/directory/doctors/new/", "/directory/knowledge/new/"]:
            with self.subTest(path=path):
                response = self.get(path)
                self.assertEqual(response.status_code, 200)
                body = response.json()
                self.assertEqual(body["version"], 1)
                self.assertIn("csrf_token", body)
                self.assertNotIn("<html", response.content.decode())
                self.assertIn("no-store", response["Cache-Control"])

    def test_detail_contracts_and_form_choices(self):
        a = self.book()
        invoice = S.issue_invoice(self.owner, a)
        recall = self.recall()
        for path, template in [(f"/appointments/{a.pk}/", "appointment_detail"), (f"/patients/{self.p.pk}/", "patient_detail"), (f"/billing/{invoice.pk}/", "invoice"), (f"/recalls/{recall.pk}/", "recall_detail")]:
            self.assertEqual(self.get(path).json()["template"], template)
        form = self.get("/appointments/new/").json()["context"]["form"]
        patient = next(f for f in form["fields"] if f["name"] == "patient")
        self.assertNotIn(str(self.op.pk), [c["value"] for c in patient["choices"]])

    def test_successful_patient_write_and_validation_roundtrip(self):
        data = {"name": "React Patient", "phone": "03000000003", "language": "en", "channel": "preview", "active": "on"}
        response = self.client.post("/patients/new/", data, **JSON)
        self.assertTrue(response.json()["redirect"].startswith("/patients/"))
        p = M.Patient.objects.get(name="React Patient")
        self.assertEqual(p.organisation_id, self.org.pk)
        bad = self.client.post("/patients/new/", {**data, "phone": "invalid"}, **JSON).json()
        phone = next(f for f in bad["context"]["form"]["fields"] if f["name"] == "phone")
        self.assertTrue(phone["errors"])
        self.assertEqual(phone["value"], "invalid")

    def test_password_form_never_echoes_password_or_hash(self):
        response = self.client.post("/team/", {"username": "owner", "password": PASSWORD}, **JSON)
        self.assertNotIn(PASSWORD, response.content.decode())
        self.assertNotIn(self.owner.user.password, response.content.decode())

    def test_notes_and_mfa_ciphertext_not_serialized_to_unentitled_staff(self):
        a = self.book()
        M.Encounter.objects.create(organisation=self.org, appointment=a, author=self.doctorm.user, body="Secret clinical note")
        response = self.get(f"/appointments/{a.pk}/")
        self.assertNotIn("Secret clinical note", response.content.decode())
        self.assertNotIn("notes", self.get(f"/patients/{self.p.pk}/").json()["context"])
        secret = encrypt(pyotp.random_base32())
        M.SecurityProfile.objects.create(user=self.owner.user, secret=secret, recovery=[make_password("recovery-private")])
        session = self.client.session; session["mfa_stamp"] = mfa_stamp(secret); session.save()
        security = self.get("/security/")
        self.assertEqual(security.json()["context"]["profile"], {"enabled": True})
        self.assertNotIn(secret, security.content.decode())
        self.assertNotIn("recovery-private", security.content.decode())

    def test_cross_clinic_and_branch_ids_rejected_for_json(self):
        a = self.book(branch=self.b2)
        self.login_as(self.reception)
        for path in [f"/patients/{self.op.pk}/", f"/appointments/{a.pk}/"]:
            response = self.get(path)
            self.assertEqual(response.status_code,404)
            self.assertIn("error",response.json())
        self.login_as(self.other)
        response=self.client.post(f"/patients/{self.p.pk}/edit/",{"name":"Attack"},**JSON)
        self.assertEqual(response.status_code,404)
        self.p.refresh_from_db(); self.assertEqual(self.p.name,"Fictional Person")

    def test_viewer_and_cashier_do_not_gain_access_via_representation(self):
        self.book()
        self.login_as(self.viewer)
        self.assertNotIn(self.p.name,self.get("/").content.decode())
        self.assertEqual(self.get("/patients/").status_code,403)
        self.assertNotIn(self.p.name,self.get("/reports/").content.decode())
        self.login_as(self.cashier)
        self.assertEqual(self.get(f"/patients/{self.p.pk}/").status_code,403)

    def test_sql_injection_is_data_not_query_structure(self):
        for attack in ["' OR 1=1 --", "'; DROP TABLE clinic_patient; --", "1 UNION SELECT password FROM auth_user"]:
            r=self.client.get("/patients/",{"q":attack},**JSON)
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json()["context"]["page"]["count"],0)
            c=Client(); c.post("/login/",{"username":attack,"password":"bad"},**JSON)
            self.assertNotIn("_auth_user_id",c.session)
        self.assertTrue(M.Patient.objects.filter(pk=self.p.pk).exists())

    def test_stored_xss_is_plain_json_data(self):
        payload='<img src=x onerror="window.__xss=1"><script>alert(1)</script>'
        self.p.name=payload;self.p.save()
        context=self.get(f"/patients/{self.p.pk}/").json()["context"]
        self.assertEqual(context["patient"]["name"],payload)
        frontend=Path(__file__).resolve().parents[1]/"frontend/components"
        self.assertFalse(any("dangerouslySetInnerHTML" in f.read_text() for f in frontend.glob("*.jsx")))

    def test_public_payload_contains_no_patient_data(self):
        self.book()
        c=Client()
        r=c.get("/book/test-clinic/",**JSON)
        self.assertEqual(r.json()["layout"],"public")
        self.assertNotIn(self.p.name,r.content.decode())
        self.assertNotIn("clinic_memberships",r.json()["context"])
        r=self.client.post(f"/appointments/{M.Appointment.objects.first().pk}/link/",**JSON)
        link=r.json()["context"]["link_url"].split("http://localhost:3000")[-1]
        response=c.get(link,**JSON)
        self.assertNotIn("patient",response.json()["context"]["a"])
        self.assertNotIn(self.p.phone,response.content.decode())

    def test_json_password_reset_pages(self):
        c=Client()
        for path in ["/password-reset/","/password-reset/done/","/reset/done/","/reset/invalid/invalid/"]:
            r=c.get(path,**JSON)
            self.assertEqual(r.status_code,200)
            self.assertTrue(r.json()["template"].startswith("registration/"))

    def test_malformed_identifiers_are_rejected_without_server_error(self):
        for path,data in [("/choose-clinic/",{"organisation":"' OR 1=1"}),("/carebot/",{"handover":"not-an-id"}),("/team/",{"deactivate":"bad"}),("/import/patients/",{"batch":"bad"})]:
            self.assertEqual(self.client.post(path,data,**JSON).status_code,400)

    def test_json_errors_do_not_expose_tracebacks(self):
        c=Client(enforce_csrf_checks=True)
        r=c.post("/login/",{"username":"owner"},**JSON)
        self.assertEqual(r.status_code,403)
        self.assertNotIn("Traceback",r.content.decode())
        self.assertEqual(c.get("/missing-screen/",**JSON).status_code,404)

    def test_csrf_checks_on_login_and_authenticated_writes(self):
        c=Client(enforce_csrf_checks=True)
        self.assertEqual(c.post("/login/",{"username":"owner","password":PASSWORD},**JSON).status_code,403)
        token=c.get("/login/",**JSON).json()["csrf_token"]
        response=c.post("/login/",{"username":"owner","password":PASSWORD},HTTP_X_CSRFTOKEN=token,**JSON)
        self.assertIn("redirect",response.json())
        self.assertEqual(c.post("/logout/",**JSON).status_code,403)
        token=c.get("/",**JSON).json()["csrf_token"]
        self.assertEqual(c.post("/logout/",HTTP_X_CSRFTOKEN=token,HTTP_ORIGIN="https://evil.invalid",**JSON).status_code,403)
        self.assertIn("redirect",c.post("/logout/",HTTP_X_CSRFTOKEN=token,**JSON).json())

    def test_login_throttling_and_general_rate_limit(self):
        c=Client()
        for _ in range(13):r=c.post("/login/",{"username":"owner","password":"bad"},**JSON)
        self.assertEqual(r.status_code,429)
        self.assertEqual(r["Retry-After"],"900")
        with patch("clinic.security.throttle",return_value=False):
            r=self.get("/patients/")
        self.assertEqual(r.status_code,429)
        self.assertIn("Retry-After",r)

    def test_read_only_clinic_rejects_json_writes(self):
        self.org.status="expired";self.org.save()
        self.assertEqual(self.get("/patients/").status_code,200)
        self.assertEqual(self.client.post("/patients/new/",{"name":"Attack"},**JSON).status_code,403)

    def test_deactivated_membership_loses_json_access(self):
        self.owner.active=False;self.owner.save()
        self.assertEqual(self.get("/patients/").status_code,403)

    def test_oversized_requests_rejected(self):
        response=self.client.post("/patients/new/",b"x",content_type="application/octet-stream",CONTENT_LENGTH=str(7*1024*1024),**JSON)
        self.assertEqual(response.status_code,413)

@override_settings(**FAST)
class MFARegression(Fixtures, TestCase):
    def test_enrolment_revokes_old_sessions_and_prevents_code_replay(self):
        old=Client();old.force_login(self.owner.user)
        body=self.client.get("/security/",**JSON).json()
        code=pyotp.TOTP(body["context"]["secret"]).now()
        result=self.client.post("/security/",{"action":"enrol","password":PASSWORD,"code":code},**JSON).json()
        self.assertTrue(result["context"]["profile"]["enabled"])
        self.assertEqual(len(result["context"]["codes"]),8)
        self.assertEqual(old.get("/patients/",**JSON).json()["redirect"],"/login/")
        c=Client();self.assertEqual(c.post("/login/",{"username":"owner","password":PASSWORD},**JSON).json()["redirect"],"/mfa/")
        c.post("/mfa/",{"code":code},**JSON)
        self.assertNotIn("_auth_user_id",c.session)
        recovery=result["context"]["codes"][0]
        self.assertEqual(c.post("/mfa/",{"code":recovery},**JSON).json()["redirect"],"/")
        self.assertIn("mfa_stamp",c.session)
        c.post("/logout/",**JSON)
        c.post("/login/",{"username":"owner","password":PASSWORD},**JSON)
        c.post("/mfa/",{"code":recovery},**JSON)
        self.assertNotIn("_auth_user_id",c.session)

    @override_settings(MFA_REQUIRED=True,MFA_REQUIRED_ALL=True)
    def test_all_staff_required_to_enrol_when_policy_enabled(self):
        self.login_as(self.reception)
        self.assertEqual(self.client.get("/patients/",**JSON).json()["redirect"],"/security/")

    def test_wrong_password_does_not_enable_mfa(self):
        body=self.client.get("/security/",**JSON).json()
        code=pyotp.TOTP(body["context"]["secret"]).now()
        self.client.post("/security/",{"action":"enrol","password":"wrong","code":code},**JSON)
        self.assertEqual(M.SecurityProfile.objects.get(user=self.owner.user).secret,"")

    def test_expired_challenge_cannot_login(self):
        secret=pyotp.random_base32();M.SecurityProfile.objects.create(user=self.owner.user,secret=encrypt(secret))
        c=Client();c.post("/login/",{"username":"owner","password":PASSWORD},**JSON)
        session=c.session;session["mfa_at"]=time.time()-301;session.save()
        self.assertEqual(c.post("/mfa/",{"code":pyotp.TOTP(secret).now()},**JSON).json()["redirect"],"/login/")
        self.assertNotIn("_auth_user_id",c.session)

class UploadValidation(TestCase):
    def form(self,name,data):return AttachmentForm(files={"file":SimpleUploadedFile(name,data)})

    def pdf(self,active=False):
        writer=PdfWriter();writer.add_blank_page(100,100)
        if active:writer.add_js("app.alert('bad')")
        stream=io.BytesIO();writer.write(stream);return stream.getvalue()

    def test_real_pdf_accepted_fake_and_active_pdf_rejected(self):
        self.assertTrue(self.form("document.pdf",self.pdf()).is_valid())
        for data in [b"%PDF-1.7\nFake",self.pdf(True),self.pdf()+b"<script>alert(1)</script>"]:
            self.assertFalse(self.form("document.pdf",data).is_valid())

    def test_encrypted_pdf_rejected(self):
        writer=PdfWriter();writer.add_blank_page(100,100);writer.encrypt("password");buf=io.BytesIO();writer.write(buf)
        self.assertFalse(self.form("secret.pdf",buf.getvalue()).is_valid())

    def test_images_reencoded_and_signature_extension_checked(self):
        buf=io.BytesIO();Image.new("RGB",(10,10)).save(buf,format="PNG")
        raw=buf.getvalue()+b"<script>bad</script>"
        form=self.form("scan.png",raw);self.assertTrue(form.is_valid())
        self.assertNotIn(b"<script>",form.cleaned_data["file"].read())
        self.assertFalse(self.form("scan.jpg",buf.getvalue()).is_valid())
        self.assertFalse(self.form("scan.html.png",buf.getvalue()).is_valid())
        self.assertFalse(self.form("scan.svg",buf.getvalue()).is_valid())

    def test_size_and_empty_rejected(self):
        self.assertFalse(self.form("scan.pdf",b"x"*(5*1024*1024+1)).is_valid())
        self.assertFalse(self.form("scan.png",b"").is_valid())

    def test_xlsx_macro_external_links_and_zip_expansion_rejected(self):
        for name,content in [("xl/vbaProject.bin",b"macro"),("xl/externalLinks/link1.xml",b"xml"),("huge",b"0"*(13*1024*1024))]:
            buf=io.BytesIO()
            with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as archive:archive.writestr(name,content)
            with self.assertRaises(ValidationError):parse_upload(SimpleUploadedFile("import.xlsx",buf.getvalue()),"patients")
