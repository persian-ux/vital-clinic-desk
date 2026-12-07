import csv, io, zipfile
from datetime import timedelta
from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError, BadRequest
from django.db import transaction
from django.http import HttpResponse, Http404
from django.shortcuts import redirect, get_object_or_404
from .presentation import render
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from . import models as M, forms as F, services as S
from .views import area, error
from .access import require, scope

FIELDS = {
    "patients": [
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
    ],
    "services": ["name", "duration", "buffer_before", "buffer_after", "fee", "active"],
}


class UploadForm(forms.Form):
    file = forms.FileField(
        help_text="CSV UTF-8 or XLSX; 2 MB, up to 500 rows. All rows must pass validation before commit."
    )


def parse_upload(f, kind):
    if f.size > 2 * 1024 * 1024:
        raise ValidationError("Maximum import size is 2 MB.")
    raw = f.read()
    rows = []
    if f.name.lower().endswith(".csv"):
        try:
            records = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
        except (UnicodeError, csv.Error):
            raise ValidationError("Use a UTF-8 CSV file.")
    elif f.name.lower().endswith(".xlsx"):
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if (
                    sum(x.file_size for x in z.infolist()) > 12 * 1024 * 1024
                    or len(z.infolist()) > 200
                ):
                    raise ValueError()
                from defusedxml.ElementTree import fromstring
                for info in z.infolist():
                    lower = info.filename.lower()
                    if "vbaproject" in lower or lower.startswith("xl/externallinks/") or lower.startswith("xl/embeddings/"):
                        raise ValueError()
                    if lower.endswith(".rels"):
                        root = fromstring(z.read(info))
                        if any(el.attrib.get("TargetMode") == "External" for el in root):
                            raise ValueError()
            from openpyxl import load_workbook

            book = load_workbook(
                io.BytesIO(raw), read_only=True, data_only=False, keep_links=False
            )
            sheet = book.active
            if sheet.max_row > 501 or sheet.max_column > 20:
                raise ValueError()
            records = []
            for row in sheet.iter_rows():
                if any(c.data_type == "f" for c in row):
                    raise ValidationError(
                        "Formulas are not allowed in imported workbooks."
                    )
                records.append([c.value for c in row])
            book.close()
        except ValidationError:
            raise
        except Exception:
            raise ValidationError(
                "Invalid or oversized XLSX workbook. Macros, formulas and external data are not supported."
            )
    else:
        raise ValidationError("Choose a .csv or .xlsx file.")
    if not records or len(records) > 501:
        raise ValidationError("Import must contain headers and at most 500 data rows.")
    headers = [str(x or "").strip() for x in records[0]]
    if (
        not headers
        or "name" not in headers
        or len(set(headers)) != len(headers)
        or any(h not in FIELDS[kind] for h in headers)
    ):
        raise ValidationError(
            "Headers must match the template, with no duplicate or unknown columns."
        )
    for index, row in enumerate(records[1:], 2):
        if not any(v is not None and str(v).strip() for v in row):
            continue
        if len(row) > len(headers):
            raise ValidationError(f"Row {index}: too many columns.")
        values = {
            h: str(row[n] if n < len(row) and row[n] is not None else "").strip()
            for n, h in enumerate(headers)
        }
        rows.append({"line": index, "data": values})
    if not rows:
        raise ValidationError("There are no data rows.")
    return rows


def validate_rows(kind, rows, m):
    result = []
    seen = set()
    for row in rows:
        d = row["data"].copy()
        warnings = []
        for key in ["appointment_consent", "recall_consent", "active"]:
            if key in d:
                if d[key].lower() not in ["true", "false", "yes", "no", "1", "0", ""]:
                    d[key] = "INVALID"
                else:
                    d[key] = d[key].lower() in ["true", "yes", "1"]
        if kind == "patients":
            d.setdefault("language", "en")
            d.setdefault("channel", "preview")
            d["active"] = True
            form = F.PatientForm(d)
            form.instance.organisation = m.organisation
        else:
            d.setdefault("active", True)
            d.setdefault("duration", 30)
            d.setdefault("buffer_before", 0)
            d.setdefault("buffer_after", 0)
            d.setdefault("fee", 0)
            form = F.directory_form("services", m, d)
        good = form.is_valid()
        errors = [f"{k}: {', '.join(v)}" for k, v in form.errors.items()]
        if any(
            v == "INVALID"
            for k, v in d.items()
            if k in ["appointment_consent", "recall_consent", "active"]
        ):
            errors.append("Boolean fields must be true/false or yes/no.")
            good = False
        if any(isinstance(v, str) and len(v) > 5000 for v in d.values()):
            errors.append("A cell exceeds the maximum length.")
            good = False
        if any(
            isinstance(v, str) and v.startswith(("=", "@", "\t", "\r"))
            for v in d.values()
        ):
            errors.append("Formula-like values are not accepted.")
            good = False
        duplicate = (d.get("name", "").casefold(), d.get("phone", ""))
        if duplicate in seen:
            warnings.append(
                "Similar row within this upload; separate records will be created."
            )
        seen.add(duplicate)
        if (
            kind == "patients"
            and d.get("phone")
            and scope(m, M.Patient)
            .filter(phone=form.cleaned_data.get("phone", ""))
            .exists()
        ):
            warnings.append(
                "A patient shares this phone; verify family contacts. No automatic merging."
            )
        if (
            kind == "services"
            and scope(m, M.Service).filter(name=d.get("name", "")).exists()
        ):
            warnings.append(
                "A service shares this name; a separate record will be created."
            )
        result.append(
            {**row, "errors": errors, "warnings": warnings, "form": form, "good": good}
        )
    return result


@area()
@require_http_methods(["GET", "POST"])
def import_data(request, kind):
    if kind not in FIELDS:
        raise Http404()
    m = request.membership
    require(m, "patients" if kind == "patients" else "settings", True)
    if request.GET.get("template") == "csv":
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = f'attachment; filename="{kind}_template.csv"'
        csv.writer(response).writerow(FIELDS[kind])
        return response
    form = UploadForm(request.POST or None, request.FILES or None)
    batch = None
    rows = []
    if request.method == "POST" and request.POST.get("batch"):
        from uuid import UUID
        try:
            UUID(request.POST["batch"])
        except (ValueError, TypeError):
            raise BadRequest("Invalid import batch.")
        with transaction.atomic():
            M.Organisation.objects.select_for_update().get(pk=m.organisation_id)
            batch = get_object_or_404(
                M.ImportBatch.objects.select_for_update(),
                token=request.POST["batch"],
                organisation=m.organisation,
                actor=m.user,
                kind=kind,
                expires__gt=timezone.now(),
            )
            if batch.committed:
                return redirect(
                    "/patients/" if kind == "patients" else "/directory/services/"
                )
            rows = validate_rows(kind, batch.rows, m)
            if all(row["good"] for row in rows):
                for row in rows:
                    if kind == "patients":
                        S.new_patient(m, row["form"].cleaned_data)
                    else:
                        obj = row["form"].save()
                        S.audit(m, obj, "service.import")
                batch.committed = True
                batch.rows = []
                batch.save()
                S.audit(m, batch, "import.commit", f"{len(rows)} {kind} records")
                return redirect(
                    "/patients/" if kind == "patients" else "/directory/services/"
                )
    elif request.method == "POST" and form.is_valid():
        try:
            parsed = parse_upload(form.cleaned_data["file"], kind)
            rows = validate_rows(kind, parsed, m)
            batch = M.ImportBatch.objects.create(
                organisation=m.organisation,
                actor=m.user,
                kind=kind,
                rows=parsed,
                expires=timezone.now() + timedelta(hours=24),
            )
            S.audit(m, batch, "import.preview", f"{len(rows)} {kind} rows")
        except ValidationError as exc:
            error(form, exc)
    return render(
        request,
        "import.html",
        {
            "title": f"Import {kind}",
            "form": form,
            "kind": kind,
            "batch": batch,
            "rows": rows,
            "valid": bool(rows) and all(row["good"] for row in rows),
        },
    )
