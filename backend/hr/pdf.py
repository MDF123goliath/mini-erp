"""Génération du bulletin de paie simplifié au format PDF (ReportLab)."""
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from settings_app.models import CompanyProfile

INK = colors.HexColor("#17212B")
LINE = colors.HexColor("#C4C8BF")
HAZARD = colors.HexColor("#E8B923")

MONTHS_FR = [
    "Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
    "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre",
]


def money(value):
    return f"{value:,.2f}".replace(",", " ").replace(".", ",")


def render_payslip_pdf(employee, payslip):
    styles = getSampleStyleSheet()
    title = ParagraphStyle("title", parent=styles["Title"], alignment=0, textColor=INK, fontSize=22)
    normal = ParagraphStyle("normal", parent=styles["Normal"], textColor=INK, leading=14)
    small = ParagraphStyle("small", parent=normal, fontSize=9, textColor=colors.HexColor("#55606B"))

    period_label = f"{MONTHS_FR[payslip['month'] - 1]} {payslip['year']}"
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        title=f"Fiche de paie {employee.matricule} - {period_label}",
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )

    profile = CompanyProfile.get()
    contact = " · ".join(filter(None, [profile.address.replace("\n", ", "), profile.phone, profile.email]))
    company = escape(profile.name) + (f"<br/>{escape(contact)}" if contact else "")

    emp_lines = [
        f"<b>{escape(employee.full_name)}</b> ({escape(employee.matricule)})",
        f"Date d'embauche : {employee.hire_date:%d/%m/%Y}",
    ]
    if employee.address:
        emp_lines.append(escape(employee.address.replace("\n", ", ")))

    story = [
        Paragraph(company, small),
        Paragraph("Bulletin de paie", title),
        Paragraph(
            f"Période : <b>{period_label}</b> ({payslip['start']:%d/%m/%Y} au {payslip['end']:%d/%m/%Y})",
            normal,
        ),
        Spacer(1, 6 * mm),
        Paragraph("<b>Salarié</b><br/>" + "<br/>".join(emp_lines), normal),
        Spacer(1, 8 * mm),
    ]

    rows = [["Rubrique", "Base / Jours", "Montant"]]
    rows.append([
        "Salaire mensuel de base",
        f"{payslip['employed_days']} / {payslip['total_month_days']} j ouvrés",
        money(payslip["prorated_salary"]),
    ])
    if payslip["absence_deduction"] > 0:
        details = []
        if payslip["absent_days"]:
            details.append(f"{payslip['absent_days']} abs.")
        if payslip["suspended_days"]:
            details.append(f"{payslip['suspended_days']} mise à pied")
        if payslip["unpaid_leave_days"]:
            details.append(f"{payslip['unpaid_leave_days']} congé sans solde")
        rows.append([
            "Retenue absences / sanctions",
            ", ".join(details),
            f"- {money(payslip['absence_deduction'])}",
        ])
    if payslip["bonus_amount"] > 0:
        rows.append(["Prime annuelle payée", "—", money(payslip["bonus_amount"])])

    rows.append(["Net à payer", "", money(payslip["net_salary"])])

    table = Table(rows, colWidths=[85 * mm, 45 * mm, 40 * mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("LINEABOVE", (0, 0), (-1, 0), 2, INK),
        ("LINEBELOW", (0, 0), (-1, -2), 0.5, LINE),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("LINEABOVE", (0, -1), (-1, -1), 1, INK),
        ("LINEBELOW", (0, -1), (-1, -1), 3, HAZARD),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story += [table, Spacer(1, 8 * mm)]

    presence_summary = (
        f"Présences : {payslip['present_days']} j (dont {payslip['late_days']} retard(s)) · "
        f"Congés payés : {payslip['paid_leave_days']} j · "
        f"Absences / non payés : {payslip['unpaid_days']} j"
    )
    story.append(Paragraph(presence_summary, small))

    doc.build(story)
    return buffer.getvalue()