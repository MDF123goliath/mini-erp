"""Rapport de gestion au format Excel (openpyxl).

Une feuille par bloc du rapport. Les chiffres sont de vrais nombres (pas du texte) ; les totaux,
la marge et les taux sont des formules, pour que le classeur reste cohérent si on corrige une cellule.
"""
from datetime import date
from decimal import Decimal
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

FONT = "Arial"
MONEY = "#,##0.00"
PERCENT = "0.0%"
INTEGER = "#,##0"
DATE = "dd/mm/yyyy"
HEADER_FILL = PatternFill("solid", start_color="0A1226")
TOTAL_FILL = PatternFill("solid", start_color="EDF1F7")
WALK_IN = "Client de passage"
NO_CATEGORY = "Sans catégorie"
BUCKETS = {"0-30": "0 à 30 jours", "31-60": "31 à 60 jours", "61-90": "61 à 90 jours", "90+": "Plus de 90 jours"}


def _num(value):
    return Decimal(value)


def _iso(value):
    return date.fromisoformat(value)


class _Sheet:
    """Petit utilitaire : écrit des lignes mises en forme et mémorise la largeur des colonnes."""

    def __init__(self, ws):
        self.ws = ws
        self.row = 1
        self.widths = {}

    def _put(self, column, value, *, fmt=None, bold=False, fill=None, color=None, align=None):
        cell = self.ws.cell(row=self.row, column=column, value=value)
        cell.font = Font(name=FONT, size=10, bold=bold, color=color)
        if fmt:
            cell.number_format = fmt
        if fill:
            cell.fill = fill
        if align:
            cell.alignment = Alignment(horizontal=align, vertical="center")
        shown = len(str(value)) if value is not None and not str(value).startswith("=") else 12
        self.widths[column] = max(self.widths.get(column, 8), min(shown + 3, 60))
        return cell

    def title(self, text):
        self._put(1, text, bold=True)
        self.ws.cell(row=self.row, column=1).font = Font(name=FONT, size=14, bold=True)
        self.row += 1

    def note(self, text):
        self._put(1, text)
        self.ws.cell(row=self.row, column=1).font = Font(name=FONT, size=9, italic=True, color="55606B")
        self.widths[1] = max(self.widths.get(1, 8), 8)  # une note longue déborde sur les colonnes voisines
        self.row += 1

    def blank(self):
        self.row += 1

    def header(self, labels, numeric_from=1):
        first = self.row
        for i, label in enumerate(labels, start=1):
            self._put(i, label, bold=True, fill=HEADER_FILL, color="FFFFFF", align="right" if i > numeric_from else "left")
        self.row += 1
        return first

    def line(self, values, formats=(), bold=False, fill=None):
        for i, value in enumerate(values, start=1):
            fmt = formats[i - 1] if i <= len(formats) else None
            self._put(i, value, fmt=fmt, bold=bold, fill=fill, align="right" if fmt else None)
        self.row += 1
        return self.row - 1

    def finish(self, freeze=None):
        for column, width in self.widths.items():
            self.ws.column_dimensions[get_column_letter(column)].width = width
        if freeze:
            self.ws.freeze_panes = freeze


def render_report_xlsx(report):
    wb = Workbook()
    wb.remove(wb.active)
    period = report["period"]

    # --- Résumé -----------------------------------------------------------
    s = _Sheet(wb.create_sheet("Résumé"))
    s.title("Rapport de gestion")
    s.note(f"Période : du {_iso(period['from']):%d/%m/%Y} au {_iso(period['to']):%d/%m/%Y}")
    s.blank()
    summary = report["summary"]
    if summary:
        s.header(["Indicateur", "Valeur"])
        revenue = s.line(["Chiffre d'affaires", _num(summary["revenue"])], (None, MONEY))
        cost = s.line(["Coût des marchandises vendues", _num(summary["cost_of_goods"])], (None, MONEY))
        margin = s.line(["Marge brute", f"=B{revenue}-B{cost}"], (None, MONEY), bold=True)
        s.line(["Taux de marge", f'=IF(B{revenue}=0,"",B{margin}/B{revenue})'], (None, PERCENT))
        count = s.line(["Nombre de ventes", summary["sales_count"]], (None, INTEGER))
        s.line(["Panier moyen", f"=IF(B{count}=0,0,B{revenue}/B{count})"], (None, MONEY))
        s.line(["Encaissé sur la période", _num(summary["collected"])], (None, MONEY))
        s.line(["Reste à encaisser (toutes les factures impayées)", _num(summary["receivable"])], (None, MONEY))
        s.blank()
        s.note("Hors réservations en attente et ventes annulées.")
        if summary["cost_is_estimated"]:
            s.note("Certaines ventes datent d'avant l'enregistrement du coût : leur marge utilise le prix d'achat actuel.")
    else:
        s.note("Votre rôle ne donne pas accès aux données de ventes.")
    s.finish()
    s.ws.column_dimensions["A"].width = 50
    s.ws.column_dimensions["B"].width = 20

    # --- Ventes par mois ----------------------------------------------------
    months = report["by_month"]
    if months:
        s = _Sheet(wb.create_sheet("Ventes par mois"))
        s.header(["Mois", "Ventes", "Chiffre d'affaires", "Marge", "Taux de marge"])
        first = s.row
        for m in months:
            r = s.row
            s.line(
                [m["month"], m["count"], _num(m["revenue"]), _num(m["margin"]), f'=IF(C{r}=0,"",D{r}/C{r})'],
                (None, INTEGER, MONEY, MONEY, PERCENT),
            )
        last, r = s.row - 1, s.row
        s.line(
            ["Total", f"=SUM(B{first}:B{last})", f"=SUM(C{first}:C{last})", f"=SUM(D{first}:D{last})", f'=IF(C{r}=0,"",D{r}/C{r})'],
            (None, INTEGER, MONEY, MONEY, PERCENT), bold=True, fill=TOTAL_FILL,
        )
        s.finish("A2")

    # --- Clients ---------------------------------------------------------------
    if report["top_customers"] is not None:
        s = _Sheet(wb.create_sheet("Clients"))
        s.header(["Client", "Ventes", "Chiffre d'affaires", "Reste dû"])
        for c in report["top_customers"]:
            s.line([c["name"] or WALK_IN, c["sales_count"], _num(c["revenue"]), _num(c["balance_due"])], (None, INTEGER, MONEY, MONEY))
        s.finish("A2")

    # --- Articles ----------------------------------------------------------------
    if report["top_articles"] is not None:
        s = _Sheet(wb.create_sheet("Articles"))
        s.header(["Référence", "Article", "Quantité", "Chiffre d'affaires", "Marge", "Taux de marge"], numeric_from=2)
        for a in report["top_articles"]:
            r = s.row
            s.line(
                [a["sku"], a["name"], a["quantity"], _num(a["revenue"]), _num(a["margin"]), f'=IF(D{r}=0,"",E{r}/D{r})'],
                (None, None, INTEGER, MONEY, MONEY, PERCENT),
            )
        s.blank()
        s.note("Marge calculée avant les remises accordées sur l'ensemble d'une vente.")
        s.finish("A2")

    # --- Créances -------------------------------------------------------------------
    rec = report["receivables"]
    if rec:
        s = _Sheet(wb.create_sheet("Créances"))
        s.note(f"Situation au {_iso(rec['as_of']):%d/%m/%Y}")
        s.header(["Ancienneté", "Factures", "Montant"])
        first = s.row
        for b in rec["buckets"]:
            s.line([BUCKETS[b["key"]], b["count"], _num(b["amount"])], (None, INTEGER, MONEY))
        last = s.row - 1
        s.line(["Total", f"=SUM(B{first}:B{last})", f"=SUM(C{first}:C{last})"], (None, INTEGER, MONEY), bold=True, fill=TOTAL_FILL)
        if rec["oldest"]:
            s.blank()
            s.header(["Facture", "Client", "Émise le", "Ancienneté (jours)", "Total", "Reste dû"], numeric_from=2)
            for o in rec["oldest"]:
                s.line(
                    [o["number"], o["customer_name"] or WALK_IN, _iso(o["issue_date"]), o["age_days"], _num(o["total"]), _num(o["balance"])],
                    (None, None, DATE, INTEGER, MONEY, MONEY),
                )
        s.finish()

    # --- Stock ---------------------------------------------------------------------
    stock = report["stock"]
    if stock:
        s = _Sheet(wb.create_sheet("Stock"))
        s.header(["Catégorie", "Articles", "Unités", "Valeur d'achat", "Valeur de vente"])
        first = s.row
        for c in stock["by_category"]:
            s.line(
                [c["name"] or NO_CATEGORY, c["articles"], c["units"], _num(c["cost_value"]), _num(c["sale_value"])],
                (None, INTEGER, INTEGER, MONEY, MONEY),
            )
        last = s.row - 1
        if last >= first:
            s.line(
                ["Total"] + [f"=SUM({col}{first}:{col}{last})" for col in "BCDE"],
                (None, INTEGER, INTEGER, MONEY, MONEY), bold=True, fill=TOTAL_FILL,
            )
        if stock["low_stock"]:
            s.blank()
            s.note(f"Articles à réapprovisionner ({stock['low_stock_count']})")
            s.header(["Référence", "Article", "Stock", "Seuil"], numeric_from=2)
            for a in stock["low_stock"]:
                s.line([a["sku"], a["name"], a["stock"], a["threshold"]], (None, None, INTEGER, INTEGER))
        s.finish()

    # --- Achats -----------------------------------------------------------------------
    purchases = report["purchases"]
    if purchases:
        s = _Sheet(wb.create_sheet("Achats"))
        s.header(["Indicateur", "Nombre", "Montant"])
        s.line(["Livraisons reçues sur la période", purchases["received_count"], _num(purchases["received_cost"])], (None, INTEGER, MONEY))
        s.line(["Commandes fournisseurs en cours : reste à recevoir", purchases["open_orders_count"], _num(purchases["open_orders_remaining"])], (None, INTEGER, MONEY))
        s.finish()
        s.ws.column_dimensions["A"].width = 52

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
