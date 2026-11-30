"""Génération du bon de commande fournisseur au format PDF (ReportLab)."""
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


def money(value):
    return f"{value:,.2f}".replace(",", " ").replace(".", ",")


def render_purchase_order_pdf(po):
    styles = getSampleStyleSheet()
    title = ParagraphStyle("title", parent=styles["Title"], alignment=0, textColor=INK, fontSize=22)
    normal = ParagraphStyle("normal", parent=styles["Normal"], textColor=INK, leading=14)
    small = ParagraphStyle("small", parent=normal, fontSize=9, textColor=colors.HexColor("#55606B"))

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        title=f"Bon de commande {po.reference}",
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )

    profile = CompanyProfile.get()
    contact = " · ".join(filter(None, [profile.address.replace("\n", ", "), profile.phone, profile.email]))
    company = escape(profile.name) + (f"<br/>{escape(contact)}" if contact else "")

    supplier = po.supplier
    supplier_lines = [f"<b>{escape(supplier.name)}</b>"]
    if supplier.contact_name:
        supplier_lines.append(f"Contact : {escape(supplier.contact_name)}")
    if supplier.phone or supplier.email:
        supplier_lines.append(escape(" · ".join(filter(None, [supplier.phone, supplier.email]))))
    if supplier.address:
        supplier_lines.append(escape(supplier.address.replace("\n", ", ")))

    expected = f"&nbsp;&nbsp; Livraison souhaitée : {po.expected_date:%d/%m/%Y}" if po.expected_date else ""
    story = [
        Paragraph(company, small),
        Paragraph(f"Bon de commande {po.reference}", title),
        Paragraph(
            f"Date : {po.order_date:%d/%m/%Y}{expected} &nbsp;&nbsp; Statut : {escape(po.get_status_display())}",
            normal,
        ),
        Spacer(1, 6 * mm),
        Paragraph("<b>Fournisseur</b><br/>" + "<br/>".join(supplier_lines), normal),
        Spacer(1, 8 * mm),
    ]

    rows = [["Article", "Commandé", "Reçu", "Coût unitaire", "Total"]]
    total = 0
    for line in po.lines.select_related("article"):
        total += line.line_total
        rows.append([
            Paragraph(escape(f"{line.article.sku} - {line.article.name}"), normal),
            str(line.quantity),
            str(line.received_quantity),
            money(line.unit_cost),
            money(line.line_total),
        ])

    table = Table(rows, colWidths=[76 * mm, 22 * mm, 18 * mm, 27 * mm, 27 * mm], repeatRows=1)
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

    summary = Table([["Total commande", money(total)]], colWidths=[55 * mm, 35 * mm], hAlign="RIGHT")
    summary.setStyle(TableStyle([
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
        ("LINEABOVE", (0, 0), (-1, 0), 1, INK),
        ("LINEBELOW", (0, -1), (-1, -1), 3, HAZARD),
    ]))
    story.append(summary)

    if po.note:
        story += [Spacer(1, 8 * mm), Paragraph(f"<b>Note :</b> {escape(po.note)}", normal)]

    doc.build(story)
    return buffer.getvalue()