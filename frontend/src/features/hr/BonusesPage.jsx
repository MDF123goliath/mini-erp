import { bonusesApi } from "../../api/hr.js";
import ActionButton from "../../components/ActionButton.jsx";
import Badge from "../../components/Badge.jsx";
import CrudPage from "../../components/CrudPage.jsx";
import { optionsFromMap } from "../../components/options.js";
import { formatDateTime, formatMoney, formatPercent } from "../../utils/format.js";
import { BONUS_STATUS } from "./badges.jsx";
import { t } from "../../i18n/index.js";

const columns = [
  { key: "employee_name", header: "Employé", sub: (b) => b.matricule },
  { key: "rule", header: "Règle appliquée", render: (b) => b.rule_name ?? b.computed_details?.rule ?? "—" },
  { key: "rate", header: "Assiduité", align: "end", render: (b) => formatPercent(b.computed_details?.attendance_rate) },
  { key: "seniority", header: "Ancienneté", align: "end", render: (b) => (b.computed_details?.seniority_months == null ? "—" : t("{months} mois", { months: b.computed_details.seniority_months })) },
  { key: "amount", header: "Montant", align: "end", render: (b) => <strong>{formatMoney(b.amount)}</strong> },
  {
    key: "status",
    header: "Statut",
    render: (b) => <Badge map={BONUS_STATUS} value={b.status} />,
    sub: (b) => (b.paid_at ? t("le {date}", { date: formatDateTime(b.paid_at) }) : null),
  },
];

export default function BonusesPage() {
  return (
    <>
      <p className="subtitle" style={{ marginBottom: "1rem" }}>
        {t("Le calcul applique les règles de prime actives à chaque employé actif (assiduité, ancienneté, rôle) et garde la règle la plus avantageuse. Les primes validées ou payées ne sont jamais recalculées.")}
      </p>
      <CrudPage
        api={bonusesApi}
        module="hr"
        columns={columns}
        filters={[
          { name: "year", label: "Année", type: "number", min: 2000, max: 2100, defaultValue: new Date().getFullYear() },
          { name: "status", label: "Statut", type: "select", options: optionsFromMap(BONUS_STATUS) },
        ]}
        params={{ ordering: "-amount" }}
        toolbar={({ canWrite, filters, reload, setActionError }) =>
          canWrite && (
            <ActionButton
              variant="primary"
              onAction={() => bonusesApi.compute(Number(filters.year))}
              onDone={reload}
              onError={setActionError}
            >
              {t("Calculer les primes {year}", { year: filters.year })}
            </ActionButton>
          )
        }
        rowActions={(bonus, { reload, canWrite, setActionError }) =>
          canWrite && (
            <>
              {bonus.status === "draft" && (
                <ActionButton onAction={() => bonusesApi.validate(bonus.id)} onDone={reload} onError={setActionError}>
                  {t("Valider")}
                </ActionButton>
              )}
              {bonus.status === "validated" && (
                <ActionButton
                  confirm={t("Marquer la prime de {name} comme payée ?", { name: bonus.employee_name })}
                  onAction={() => bonusesApi.pay(bonus.id)}
                  onDone={reload}
                  onError={setActionError}
                >
                  {t("Marquer payée")}
                </ActionButton>
              )}
            </>
          )
        }
        empty="Aucune prime pour cette année. Lancez le calcul : elles apparaissent quand une règle de prime active s'applique à un employé."
        emptyFiltered="Aucune prime avec ce statut."
      >
        {({ rows }) =>
          rows.length > 0 && (
            <p className="total">{t("Total de cette page :")} {formatMoney(rows.reduce((sum, b) => sum + Number(b.amount), 0))}</p>
          )
        }
      </CrudPage>
    </>
  );
}
