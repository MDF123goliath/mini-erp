import { useMemo, useState } from "react";

import { dashboardApi } from "../../api/dashboard.js";
import Alert from "../../components/Alert.jsx";
import FormField from "../../components/FormField.jsx";
import { useList } from "../../hooks/useList.js";
import { formatMoney, formatPercent } from "../../utils/format.js";
import "../../components/ui.css";
import "./dashboard.css";
import Figure from "./Figure.jsx";
import { monthsLong } from "../../utils/months.js";
import MonthlyChart from "./MonthlyChart.jsx";
import { t } from "../../i18n/index.js";

const capitalize = (text) => text.charAt(0).toUpperCase() + text.slice(1);

function Indicator({ label, name, detail, value }) {
  return (
    <li className="indicator">
      <span className="indicator__label">{label}</span>
      <span>
        <span className="indicator__name">{name}</span>
        {detail && <span className="sub">{detail}</span>}
      </span>
      <span className="indicator__value">{value}</span>
    </li>
  );
}

const plural = (n, one, many) => t(n > 1 ? many : one, { n });

export default function DashboardPage() {
  const [year, setYear] = useState(new Date().getFullYear());
  const params = useMemo(() => ({ year }), [year]);
  const { data, loading, error } = useList(dashboardApi.overview, params);

  const years = [...(data?.years ?? [year])].reverse();
  const MONTHS_LONG = monthsLong();
  const { totals, sales, deliveries, top_articles: topArticles, attendance } = data ?? {};
  const best = topArticles?.[0];
  const hasAnyAccess = data && (data.access.inventory || data.access.sales || data.access.hr);

  return (
    <>
      <div className="dash__header">
        <div>
          <h1 className="title">{t("Tableau de bord")}</h1>
          <p className="subtitle">
            {t("Vue d'ensemble de l'année {year}", { year })}
            {loading && data ? ` · ${t("actualisation…")}` : ""}
          </p>
        </div>
        <FormField label="Année">
          <select value={year} onChange={(e) => setYear(Number(e.target.value))}>
            {years.map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </FormField>
      </div>

      <Alert messages={error} />
      {!data && loading && <p className="boot">{t("Chargement…")}</p>}
      {data && !hasAnyAccess && (
        <p className="panel">
          {t("Votre rôle donne accès au tableau de bord, mais à aucune des données qu'il affiche (Articles, Ventes, Personnel). Demandez à un administrateur d'ajuster vos droits.")}
        </p>
      )}

      {data && (
        <>
          <div className="figures">
            {totals.employees !== null && <Figure value={totals.employees} label={t("Employés actifs")} />}
            {totals.articles !== null && <Figure value={totals.articles} label={t("Articles actifs")} />}
            {totals.suppliers !== null && <Figure value={totals.suppliers} label={t("Fournisseurs actifs")} />}
            {totals.low_stock !== null && (
              <Figure value={totals.low_stock} label={t("Articles en stock bas")} alert={totals.low_stock > 0} />
            )}
          </div>

          {sales && (
            <section className="dash__section">
              <h2 className="section-title">{t("Ventes de l'année")}</h2>
              <p className="chart-summary">
                <span>
                  {t("Total :")} <strong>{formatMoney(sales.year_total)}</strong>
                </span>
                <span>
                  {t("Ventes :")} <strong>{sales.count}</strong>
                </span>
                <span>{t("Hors réservations en attente et ventes annulées.")}</span>
              </p>
              <MonthlyChart
                title={t("Ventes par mois en {year}", { year })}
                values={sales.by_month.map((m) => Number(m.total))}
                formatValue={formatMoney}
                columns={["Mois", "Ventes", "Montant"]}
                rows={sales.by_month.map((m) => [capitalize(MONTHS_LONG[m.month - 1]), m.count, formatMoney(m.total)])}
              />
              {sales.count === 0 && <p className="section-hint">{t("Aucune vente enregistrée en {year}.", { year })}</p>}
            </section>
          )}

          {deliveries && (
            <section className="dash__section">
              <h2 className="section-title">{t("Livraisons reçues")}</h2>
              <p className="chart-summary">
                <span>
                  {t("Livraisons :")} <strong>{deliveries.year_count}</strong>
                </span>
                <span>
                  {t("Quantités reçues :")} <strong>{deliveries.year_quantity}</strong>
                </span>
                <span>{t("Seules les livraisons réceptionnées comptent.")}</span>
              </p>
              <MonthlyChart
                title={t("Livraisons reçues par mois en {year}", { year })}
                values={deliveries.by_month.map((m) => m.quantity)}
                formatValue={(v) => t(v > 1 ? "{n} articles reçus" : "{n} article reçu", { n: v })}
                columns={["Mois", "Livraisons", "Quantités", "Coût"]}
                rows={deliveries.by_month.map((m) => [
                  capitalize(MONTHS_LONG[m.month - 1]),
                  m.count,
                  m.quantity,
                  formatMoney(m.cost),
                ])}
              />
              {deliveries.year_count === 0 && (
                <p className="section-hint">{t("Aucune livraison réceptionnée en {year}. Le graphique montre les quantités reçues.", { year })}</p>
              )}
            </section>
          )}

          {(topArticles || attendance) && (
            <section className="dash__section">
              <h2 className="section-title">{t("Indicateurs")}</h2>
              <ul className="indicators">
                {topArticles && (
                  <Indicator
                    label={t("Article le plus vendu")}
                    name={best ? best.name : t("Aucune vente")}
                    detail={best ? best.sku : undefined}
                    value={best ? `${plural(best.quantity, "{n} vendu", "{n} vendus")} · ${formatMoney(best.revenue)}` : "—"}
                  />
                )}
                {attendance && (
                  <>
                    <Indicator
                      label={t("Personnel le plus présent")}
                      name={attendance.most_present?.employee_name ?? t("Aucune donnée")}
                      detail={attendance.most_present?.matricule}
                      value={attendance.most_present ? formatPercent(attendance.most_present.attendance_rate) : "—"}
                    />
                    <Indicator
                      label={t("Personnel le moins présent")}
                      name={
                        attendance.least_present?.employee_name ??
                        t(attendance.ranked_count === 1 ? "Un seul employé classé" : "Aucune donnée")
                      }
                      detail={
                        attendance.least_present
                          ? plural(attendance.least_present.absent_days, "{n} jour d'absence", "{n} jours d'absence")
                          : undefined
                      }
                      value={attendance.least_present ? formatPercent(attendance.least_present.attendance_rate) : "—"}
                    />
                  </>
                )}
              </ul>

              {topArticles && topArticles.length > 1 && (
                <>
                  <h3 className="section-title" style={{ fontSize: "1.05rem", marginTop: "2rem" }}>
                    {t("Articles les plus vendus")}
                  </h3>
                  <div className="table-wrap" style={{ maxWidth: "54rem" }}>
                    <table className="table">
                      <thead>
                        <tr>
                          <th>{t("Article")}</th>
                          <th className="num">{t("Quantité")}</th>
                          <th className="num">{t("Chiffre d'affaires")}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {topArticles.map((a) => (
                          <tr key={a.id}>
                            <td>
                              {a.name}
                              <span className="sub">{a.sku}</span>
                            </td>
                            <td className="num">{a.quantity}</td>
                            <td className="num">{formatMoney(a.revenue)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
              {attendance && (
                <p className="section-hint" style={{ marginTop: "1rem" }}>
                  {t("Assiduité = jours de présence sur les jours ouvrés attendus (congés approuvés exclus), du 1er janvier à aujourd'hui pour l'année en cours.")}
                </p>
              )}
            </section>
          )}
        </>
      )}
    </>
  );
}
