from io import BytesIO
import re
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo
from django.conf import settings
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
import arabic_reshaper
from bidi.algorithm import get_display

FONT = "VitalSans"


def paragraph(value, size=10, color="#203b3b"):
    text = get_display(arabic_reshaper.reshape(str(value)))
    text = re.sub(
        r"([\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]+)",
        r'<font name="VitalArabic">\1</font>',
        escape(text),
    )
    return Paragraph(
        text,
        ParagraphStyle(
            "Vital",
            fontName=FONT,
            fontSize=size,
            leading=size * 1.6,
            textColor=colors.HexColor(color),
        ),
    )


def document(title, org, lines, table_rows=None):
    if FONT not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(
            TTFont(FONT, str(settings.BASE_DIR / "static/fonts/DejaVuSans.ttf"))
        )
    if "VitalArabic" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(
            TTFont(
                "VitalArabic",
                str(settings.BASE_DIR / "static/fonts/NotoNaskhArabic-Regular.ttf"),
            )
        )
    buf = BytesIO()
    pdf = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=42,
        leftMargin=42,
        topMargin=42,
        bottomMargin=42,
        title=title,
        author=org.name,
    )
    story = [paragraph(org.name, 21, "#0e6c65"), paragraph(title, 14), Spacer(1, 18)]
    for line in lines:
        story.extend([paragraph(line), Spacer(1, 8)])
    if table_rows:
        rows = [[paragraph(v, 9) for v in row] for row in table_rows]
        table = Table(
            rows,
            repeatRows=1,
            hAlign="LEFT",
            colWidths=[(A4[0] - 84) / len(rows[0])] * len(rows[0]),
        )
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5f2ed")),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#dce7e2")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 9),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.extend([Spacer(1, 16), table])
    story.extend(
        [
            Spacer(1, 25),
            paragraph("Vital ClinicDesk · by Digital Portal Official", 8, "#69807f"),
        ]
    )
    pdf.build(story)
    buf.seek(0)
    return buf


def invoice_document(invoice):
    i = invoice
    lines = [
        f"Invoice: {i.number}",
        f"Patient: {i.patient.name} · {i.patient.number}",
        f"Issued: {i.created_at.astimezone(ZoneInfo(i.organisation.timezone)):%d %b %Y %H:%M} ({i.organisation.timezone})",
        f"Service: {i.description}",
        f"Subtotal: {i.subtotal} {i.organisation.currency}",
        f"Discount: {i.discount} | Tax rate: {i.tax_rate}%",
        f"Total issued: {i.total} | Credit notes: {i.credited}",
        f"Payments: {i.paid} | Refunds: {i.refunded} | Balance: {i.balance}",
        "Payments are manually recorded. No payment gateway or tax-authority verification is implied.",
    ]
    rows = [["Entry date", "Kind", "Amount", "Method / reference"]] + [
        [
            e.created_at.astimezone(ZoneInfo(i.organisation.timezone)).strftime(
                "%Y-%m-%d %H:%M"
            ),
            e.kind,
            str(e.amount),
            e.method + " / " + e.reference,
        ]
        for e in i.entries.order_by("created_at")
    ]
    return document("Service invoice & payment summary", i.organisation, lines, rows)


def appointment_document(a):
    return document(
        "Appointment slip",
        a.organisation,
        [
            f"Patient: {a.patient.name} · {a.patient.number}",
            f"State: {a.get_status_display()}",
            f"Date: {a.start.astimezone(ZoneInfo(a.branch.timezone)):%d %b %Y %H:%M} ({a.branch.timezone})",
            f"Clinician: {a.doctor.name}",
            f"Service: {a.service_name or a.service.name}",
            f"Location: {a.branch.name} · {a.branch.address}",
            f"Contact: {a.branch.phone or a.organisation.phone}",
            "Requested appointments remain unconfirmed until reception approves the booking.",
        ],
    )
