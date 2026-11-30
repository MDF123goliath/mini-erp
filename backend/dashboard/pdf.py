"""Rapport de gestion au format PDF (ReportLab)."""
from datetime import date
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from sales.pdf import HAZARD, INK, LINE, money as _money
from settings_app.models import CompanyProfile

MUTED = colors.HexColor("#55606B")
WALK_IN = "Client de passage"
NO_CATEGORY = "Sans catégorie"


def money(value):
    return _money(Decimal(value))


def fmt_date(iso):
    return date.fromisoformat(iso).strftime("%d/%m/%Y")


def render_report_pdf(report):
    styles = getSampleStyleSheet()
    title = ParagraphStyle("title", parent=styles["Title"], alignment=0, textColor=INK, fontSize=22)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=INK, spaceBefore=10, spaceAfter=4)
    normal = ParagraphStyle("normal", parent=styles["Normal"], textColor=INK, leading=14)
    small = ParagraphStyle("small", parent=normal, fontSize=9, textColor=MUTED)

    def table(rows, widths, right_from=1):
        t = Table(rows, colWidths=[w * mm for w in widths], repeatRows=1)
        t.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("TEXTCOLOR", (0, 0), (-1, -1), INK),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("LINEABOVE", (0, 0), (-1, 0), 1.5, INK),
            ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
            ("ALIGN", (right_from, 0), (-1, -1), "RIGHT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        return t

    def cell(text):
        return Paragraph(escape(str(text)), normal)

    buffer = BytesIO()
    period = report["period"]
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, title="Rapport de gestion",
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
    )
    profile = CompanyProfile.get()
    story = [
        Paragraph(escape(profile.name), small),
        Paragraph("Rapport de gestion", title),
        Paragraph(f"Du {fmt_date(period['from'])} au {fmt_date(period['to'])}", normal),
    ]

    s = report["summary"]
    if s:
        story.append(Paragraph("Résultats de la période", h2))
        margin_rate = f"{s['margin_rate']:.1f} %".replace(".", ",") if s["margin_rate"] is not None else "—"
        story.append(table([
            ["Indicateur", "Valeur"],
            ["Chiffre d'affaires", money(s["revenue"])],
            ["Coût des marchandises vendues", money(s["cost_of_goods"])],
            ["Marge brute", money(s["gross_margin"])],
            ["Taux de marge", margin_rate],
            ["Nombre de ventes", str(s["sales_count"])],
            ["Panier moyen", money(s["average_basket"])],
            ["Encaissé sur la période", money(s["collected"])],
            ["Reste à encaisser (toutes factures)", money(s["receivable"])],
        ], [110, 62]))
        if s["cost_is_estimated"]:
            story.append(Paragraph(
                "Certaines ventes datent d'avant l'enregistrement du coût : leur marge utilise le prix d'achat actuel.", small))

        story.append(Paragraph("Ventes par mois", h2))
        story.append(table(
            [["Mois", "Ventes", "Chiffre d'affaires", "Marge"]]
            + [[m["month"], str(m["count"]), money(m["revenue"]), money(m["margin"])] for m in report["by_month"]],
            [40, 25, 55, 52],
        ))

    if report["top_customers"]:
        story.append(Paragraph("Meilleurs clients", h2))
        story.append(table(
            [["Client", "Ventes", "Chiffre d'affaires", "Reste dû"]]
            + [[cell(c["name"] or WALK_IN), str(c["sales_count"]), money(c["revenue"]), money(c["balance_due"])]
               for c in report["top_customers"]],
            [70, 20, 45, 37],
        ))
    if report["top_articles"]:
        story.append(Paragraph("Articles les plus rentables", h2))
        story.append(table(
            [["Article", "Qté", "Chiffre d'affaires", "Marge"]]
            + [[cell(f"{a['sku']} - {a['name']}"), str(a["quantity"]), money(a["revenue"]), money(a["margin"])]
               for a in report["top_articles"]],
            [80, 15, 40, 37],
        ))
        story.append(Paragraph("Marge calculée avant remises accordées sur l'ensemble d'une vente.", small))

    r = report["receivables"]
    if r:
        story.append(Paragraph(f"Créances clients au {fmt_date(r['as_of'])}", h2))
        story.append(Paragraph(f"Total à encaisser : <b>{money(r['total'])}</b> ({r['count']} factures)", normal))
        story.append(Spacer(1, 2 * mm))
        story.append(table(
            [["Ancienneté (jours)", "Factures", "Montant"]]
            + [[b["key"], str(b["count"]), money(b["amount"])] for b in r["buckets"]],
            [70, 40, 62],
        ))
        if r["oldest"]:
            story.append(Spacer(1, 3 * mm))
            story.append(table(
                [["Facture", "Client", "Émise le", "Reste dû"]]
                + [[o["number"], cell(o["customer_name"] or WALK_IN), fmt_date(o["issue_date"]), money(o["balance"])]
                   for o in r["oldest"]],
                [40, 60, 30, 42],
            ))

    st = report["stock"]
    if st:
        story.append(Paragraph("Stock valorisé", h2))
        story.append(Paragraph(
            f"Valeur au prix d'achat : <b>{money(st['cost_value'])}</b> &nbsp; Valeur au prix de vente : "
            f"<b>{money(st['sale_value'])}</b> &nbsp; Unités : {st['units']}", normal))
        story.append(Spacer(1, 2 * mm))
        story.append(table(
            [["Catégorie", "Unités", "Valeur d'achat", "Valeur de vente"]]
            + [[cell(c["name"] or NO_CATEGORY), str(c["units"]), money(c["cost_value"]), money(c["sale_value"])]
               for c in st["by_category"]],
            [70, 20, 41, 41],
        ))
        if st["low_stock"]:
            story.append(Paragraph(f"Articles à réapprovisionner ({st['low_stock_count']})", h2))
            story.append(table(
                [["Article", "Stock", "Seuil"]]
                + [[cell(f"{a['sku']} - {a['name']}"), str(a["stock"]), str(a["threshold"])] for a in st["low_stock"]],
                [112, 30, 30],
            ))

    pu = report["purchases"]
    if pu:
        story.append(Paragraph("Achats", h2))
        story.append(table([
            ["Indicateur", "Valeur"],
            [f"Livraisons reçues sur la période ({pu['received_count']})", money(pu["received_cost"])],
            [f"Commandes fournisseurs en cours ({pu['open_orders_count']}) : reste à recevoir", money(pu["open_orders_remaining"])],
        ], [120, 52]))

    doc.build(story)
    return buffer.getvalue()
