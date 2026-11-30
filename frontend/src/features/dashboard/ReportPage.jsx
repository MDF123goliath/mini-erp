import { useMemo, useState } from "react";

import { dashboardApi } from "../../api/dashboard.js";
import ActionButton from "../../components/ActionButton.jsx";
import Alert from "../../components/Alert.jsx";
import FormField from "../../components/FormField.jsx";
import { useList } from "../../hooks/useList.js";
import { getLocale, t } from "../../i18n/index.js";
import { formatDate, formatMoney, formatPercent } from "../../utils/format.js";
import "../../components/ui.css";
import "./dashboard.css";
import Figure from "./Figure.jsx";
import MonthlyChart from "./MonthlyChart.jsx";

const pad = (n) => String(n).padStart(2, "0");
const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

const PRESETS = [
  ["year", "Cette année"],
  ["month", "Ce mois-ci"],
  ["last_month", "Le mois dernier"],
  ["last_12", "12 derniers mois"],
];

function presetRange(key) {
  const now = new Date();
  const [y, m] = [now.getFullYear(), now.getMonth()];
  if (key === "month") return [iso(new Date(y, m, 1)), iso(now)];
  if (key === "last_month") return [iso(new Date(y, m - 1, 1)), iso(new Date(y, m, 0))];
  if (key === "last_12") return [iso(new Date(y, m - 11, 1)), iso(now)];
  return [iso(new Date(y, 0, 1)), iso(now)];
}

const BUCKET_LABELS = {
  "0-30": "0 à 30 jours",
  "31-60": "31 à 60 jours",
  "61-90": "61 à 90 jours",
  "90+": "Plus de 90 jours",
};

const positive = (value) => Number(value) > 0;

function Table({ columns, rows, empty }) {
  if (rows.length === 0) return <p className="section-hint">{t(empty)}</p>;
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            {columns.map(([label, numeric]) => (
              <th key={label} className={numeric ? "num" : undefined}>
                {t(label)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((cells, r) => (
            <tr key={r}>
              {cells.map((cell, i) => (
                <td key={i} className={columns[i][1] ? "num" : undefined}>
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const named = (name, detail) => (
  <>
    {name}
    {detail && <span className="sub">{detail}</span>}
  </>
);

export default function ReportPage() {
  const [preset, setPreset] = useState("year");
  const [range, setRange] = useState(() => presetRange("year"));
  const [downloadError, setDownloadError] = useState("");
  const [from, to] = range;
  const params = useMemo(() => ({ date_from: from, date_to: to }), [from, to]);
  const { data, loading, error } = useList(dashboardApi.report, params);

  function choosePreset(key) {
    setPreset(key);
    if (key !== "custom") setRange(presetRange(key));
  }

  function editDate(index, value) {
    if (!value) return;
    setPreset("custom");
    setRange((current) => current.map((v, i) => (i === index ? value : v)));
  }

  const { summary, by_month: months, top_customers: customers, top_articles: articles } = data ?? {};
  const { receivables, stock, purchases } = data ?? {};
  const hasAnyAccess = data && (data.access.sales || data.access.inventory);

  const multiYear = months && months[0]?.month.slice(0, 4) !== months.at(-1)?.month.slice(0, 4);
  const monthDate = (key) => new Date(Number(key.slice(0, 4)), Number(key.slice(5, 7)) - 1, 1);
  const labels = months?.map((m) =>
    new Intl.DateTimeFormat(getLocale(), { month: "short", ...(multiYear && { year: "2-digit" }) }).format(monthDate(m.month)),
  );
  const longLabels = months?.map((m) =>
    new Intl.DateTimeFormat(getLocale(), { month: "long", year: "numeric" }).format(monthDate(m.month)),
  );

  return (
    <>
      <div className="dash__header">
        <div>
          <h1 className="title">{t("Rapport de gestion")}</h1>
          <p className="subtitle">
            {t("Du {from} au {to}", { from: formatDate(from), to: formatDate(to) })}
            {loading && data ? ` · ${t("actualisation…")}` : ""}
          </p>
        </div>
        <div className="report__controls">
          <FormField label="Période">
            <select value={preset} onChange={(e) => choosePreset(e.target.value)}>
              {PRESETS.map(([value, label]) => (
                <option key={value} value={value}>
                  {t(label)}
                </option>
              ))}
              <option value="custom">{t("Personnalisée")}</option>
            </select>
          </FormField>
          <FormField label="Du">
            <input type="date" value={from} max={to} onChange={(e) => editDate(0, e.target.value)} />
          </FormField>
          <FormField label="Au">
            <input type="date" value={to} min={from} onChange={(e) => editDate(1, e.target.value)} />
          </FormField>
          <ActionButton variant="default" onAction={() => dashboardApi.downloadReportPdf(params)} onError={setDownloadError}>
            Télécharger en PDF
          </ActionButton>
          <ActionButton variant="default" onAction={() => dashboardApi.downloadReportXlsx(params)} onError={setDownloadError}>
            Télécharger en Excel
          </ActionButton>
        </div>
      </div>

      <Alert messages={error || downloadError} />
      {!data && loading && <p className="boot">{t("Chargement…")}</p>}
      {data && !hasAnyAccess && (
        <p className="panel">
          {t("Votre rôle donne accès au tableau de bord, mais à aucune des données du rapport (Ventes, Articles). Demandez à un administrateur d'ajuster vos droits.")}
        </p>
      )}

      {summary && (
        <section className="dash__section">
          <h2 className="section-title">{t("Résultats de la période")}</h2>
          <div className="figures">
            <Figure compact value={formatMoney(summary.revenue)} label={t("Chiffre d'affaires")} />
            <Figure
              compact
              value={formatMoney(summary.gross_margin)}
              label={`${t("Marge brute")}${summary.margin_rate === null ? "" : ` · ${formatPercent(summary.margin_rate)}`}`}
            />
            <Figure compact value={formatMoney(summary.collected)} label={t("Encaissé sur la période")} />
            <Figure
              compact
              alert={positive(summary.receivable)}
              value={formatMoney(summary.receivable)}
              label={t("Reste à encaisser")}
            />
            <Figure value={summary.sales_count} label={t("Ventes")} />
            <Figure compact value={formatMoney(summary.average_basket)} label={t("Panier moyen")} />
          </div>
          <p className="report__note">
            {t("Hors réservations en attente et ventes annulées. Le reste à encaisser concerne toutes les factures impayées, pas seulement celles de la période.")}
            {summary.cost_is_estimated &&
              ` ${t("Certaines ventes datent d'avant l'enregistrement du coût : leur marge utilise le prix d'achat actuel.")}`}
          </p>
        </section>
      )}

      {months && (
        <section className="dash__section">
          <h2 className="section-title">{t("Chiffre d'affaires par mois")}</h2>
          <MonthlyChart
            title={t("Chiffre d'affaires par mois")}
            values={months.map((m) => Number(m.revenue))}
            labels={labels}
            longLabels={longLabels}
            formatValue={formatMoney}
            columns={["Mois", "Ventes", "Chiffre d'affaires", "Marge"]}
            rows={months.map((m, i) => [longLabels[i], m.count, formatMoney(m.revenue), formatMoney(m.margin)])}
          />
        </section>
      )}

      {(customers || articles) && (
        <section className="dash__section report__grid">
          {customers && (
            <div>
              <h2 className="section-title">{t("Meilleurs clients")}</h2>
              <Table
                empty="Aucune vente sur cette période."
                columns={[["Client"], ["Ventes", true], ["Chiffre d'affaires", true], ["Reste dû", true]]}
                rows={customers.map((c) => [
                  c.name ?? t("Client de passage"),
                  c.sales_count,
                  formatMoney(c.revenue),
                  formatMoney(c.balance_due),
                ])}
              />
            </div>
          )}
          {articles && (
            <div>
              <h2 className="section-title">{t("Articles les plus rentables")}</h2>
              <Table
                empty="Aucune vente sur cette période."
                columns={[["Article"], ["Quantité", true], ["Chiffre d'affaires", true], ["Marge", true]]}
                rows={articles.map((a) => [named(a.name, a.sku), a.quantity, formatMoney(a.revenue), formatMoney(a.margin)])}
              />
              <p className="report__note">{t("Marge calculée avant les remises accordées sur l'ensemble d'une vente.")}</p>
            </div>
          )}
        </section>
      )}

      {receivables && (
        <section className="dash__section">
          <h2 className="section-title">{t("Créances clients")}</h2>
          <p className="chart-summary">
            <span>
              {t("Total à encaisser :")} <strong>{formatMoney(receivables.total)}</strong>
            </span>
            <span>
              {t("Factures impayées :")} <strong>{receivables.count}</strong>
            </span>
            <span>{t("Situation au {date}", { date: formatDate(receivables.as_of) })}</span>
          </p>
          <div className="report__grid">
            <Table
              empty="Aucune facture impayée."
              columns={[["Ancienneté"], ["Factures", true], ["Montant", true]]}
              rows={receivables.buckets.map((b) => [t(BUCKET_LABELS[b.key]), b.count, formatMoney(b.amount)])}
            />
            {receivables.oldest.length > 0 && (
              <Table
                empty=""
                columns={[["Facture"], ["Émise le"], ["Jours", true], ["Reste dû", true]]}
                rows={receivables.oldest.map((o) => [
                  named(o.number, o.customer_name ?? t("Client de passage")),
                  formatDate(o.issue_date),
                  o.age_days,
                  formatMoney(o.balance),
                ])}
              />
            )}
          </div>
        </section>
      )}

      {stock && (
        <section className="dash__section">
          <h2 className="section-title">{t("Stock valorisé")}</h2>
          <div className="figures">
            <Figure compact value={formatMoney(stock.cost_value)} label={t("Valeur au prix d'achat")} />
            <Figure compact value={formatMoney(stock.sale_value)} label={t("Valeur au prix de vente")} />
            <Figure value={stock.units} label={t("Unités en stock")} />
            <Figure value={stock.low_stock_count} label={t("Articles en stock bas")} alert={stock.low_stock_count > 0} />
          </div>
          <div className="report__grid" style={{ marginTop: "1.5rem" }}>
            <Table
              empty="Aucun article actif."
              columns={[["Catégorie"], ["Unités", true], ["Valeur d'achat", true], ["Valeur de vente", true]]}
              rows={stock.by_category.map((c) => [
                c.name ?? t("Sans catégorie"),
                c.units,
                formatMoney(c.cost_value),
                formatMoney(c.sale_value),
              ])}
            />
            {stock.low_stock.length > 0 && (
              <div>
                <h3 className="report__sub-title">{t("Articles à réapprovisionner")}</h3>
                <Table
                  empty=""
                  columns={[["Article"], ["Stock", true], ["Seuil", true]]}
                  rows={stock.low_stock.map((a) => [named(a.name, a.sku), a.stock, a.threshold])}
                />
              </div>
            )}
          </div>
        </section>
      )}

      {purchases && (
        <section className="dash__section">
          <h2 className="section-title">{t("Achats")}</h2>
          <div className="figures">
            <Figure
              compact
              value={formatMoney(purchases.received_cost)}
              label={t("Livraisons reçues sur la période ({n})", { n: purchases.received_count })}
            />
            <Figure
              compact
              value={formatMoney(purchases.open_orders_remaining)}
              label={t("Reste à recevoir sur {n} commandes en cours", { n: purchases.open_orders_count })}
            />
          </div>
        </section>
      )}
    </>
  );
}
