"""Génération de la facture au format PDF (ReportLab)."""
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from settings_app.models import CompanyProfile
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

INK = colors.HexColor("#17212B")
LINE = colors.HexColor("#C4C8BF")
HAZARD = colors.HexColor("#E8B923")


def money(value):
    """12345.5 -> '12 345,50'."""
    return f"{value:,.2f}".replace(",", " ").replace(".", ",")


def render_invoice_pdf(invoice):
    sale = invoice.sale
    styles = getSampleStyleSheet()
    title = ParagraphStyle("title", parent=styles["Title"], alignment=0, textColor=INK, fontSize=22)
    normal = ParagraphStyle("normal", parent=styles["Normal"], textColor=INK, leading=14)
    small = ParagraphStyle("small", parent=normal, fontSize=9, textColor=colors.HexColor("#55606B"))

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, title=f"Facture {invoice.number}",
        leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
    )

    profile = CompanyProfile.get()
    contact = " · ".join(filter(None, [profile.address.replace("\n", ", "), profile.phone, profile.email]))
    company = escape(profile.name) + (f"<br/>{escape(contact)}" if contact else "")
    customer = escape(sale.customer.name) if sale.customer else "Client de passage"
    status_label = invoice.get_status_display()

    story = [
        Paragraph(company, small),
        Paragraph(f"Facture {invoice.number}", title),
        Paragraph(
            f"Date : {invoice.issue_date:%d/%m/%Y} &nbsp;&nbsp; Vente : {sale.reference} "
            f"&nbsp;&nbsp; Statut : {status_label}",
            normal,
        ),
        Spacer(1, 6 * mm),
        Paragraph(f"<b>Client</b><br/>{customer}", normal),
        Spacer(1, 8 * mm),
    ]

    rows = [["Article", "Qté", "Prix unitaire", "Total"]]
    for line in sale.lines.select_related("article"):
        rows.append([
            Paragraph(escape(f"{line.article.sku} - {line.article.name}"), normal),
            str(line.quantity),
            money(line.unit_price),
            money(line.line_total),
        ])
    table = Table(rows, colWidths=[85 * mm, 18 * mm, 32 * mm, 35 * mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("LINEABOVE", (0, 0), (-1, 0), 2, INK),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story += [table, Spacer(1, 6 * mm)]

    gross = sum(line.line_total for line in sale.lines.all())
    totals = [["Total des articles", money(gross)]]
    if sale.discount_amount:
        totals.append(["Remise", f"- {money(sale.discount_amount)}"])
    if invoice.tax_amount:
        totals.append(["Total hors taxes", money(invoice.subtotal)])
        totals.append(["Taxes", money(invoice.tax_amount)])
    totals.append(["Total à payer", money(invoice.total_amount)])
    totals.append(["Déjà payé", money(invoice.amount_paid)])
    totals.append(["Reste à payer", money(invoice.balance)])

    summary = Table(totals, colWidths=[55 * mm, 35 * mm], hAlign="RIGHT")
    summary.setStyle(TableStyle([
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("FONTNAME", (0, -3), (-1, -3), "Helvetica-Bold"),
        ("LINEABOVE", (0, -3), (-1, -3), 1, INK),
        ("LINEBELOW", (0, -1), (-1, -1), 3, HAZARD),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
    ]))
    story.append(summary)

    payments = list(invoice.payments.select_related("payment_method"))
    if payments:
        story += [Spacer(1, 8 * mm), Paragraph("<b>Paiements reçus</b>", normal), Spacer(1, 2 * mm)]
        pay_rows = [
            [f"{p.paid_at:%d/%m/%Y}", escape(p.payment_method.name), money(p.amount)]
            for p in payments
        ]
        pay_table = Table(pay_rows, colWidths=[30 * mm, 70 * mm, 35 * mm])
        pay_table.setStyle(TableStyle([
            ("TEXTCOLOR", (0, 0), (-1, -1), INK),
            ("ALIGN", (2, 0), (2, -1), "RIGHT"),
            ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
        ]))
        story.append(pay_table)

    doc.build(story)
    return buffer.getvalue()
