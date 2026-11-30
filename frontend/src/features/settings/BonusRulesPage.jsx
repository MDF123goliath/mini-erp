import { bonusRulesApi, ROLE_OPTIONS, rolesApi } from "../../api/settings.js";
import { ActiveBadge } from "../../components/Badge.jsx";
import CrudPage from "../../components/CrudPage.jsx";
import { toOptions } from "../../components/options.js";
import { useItems } from "../../hooks/useList.js";
import { formatMoney } from "../../utils/format.js";
import { t } from "../../i18n/index.js";

const RULE_TYPES = {
  fixed: { label: "Montant fixe", valueLabel: "Montant", hint: "Le même montant pour chaque employé éligible." },
  percent_salary: {
    label: "Pourcentage du salaire",
    valueLabel: "Pourcentage du salaire de base (%)",
    hint: "100 % = un mois de salaire (treizième mois).",
  },
  attendance_based: {
    label: "Proportionnelle à l'assiduité",
    valueLabel: "Montant maximum",
    hint: "Montant maximum multiplié par le taux d'assiduité de l'employé.",
  },
};

function valueText(rule) {
  if (rule.rule_type === "percent_salary") return t("{value} % du salaire", { value: Number(rule.value) });
  if (rule.rule_type === "attendance_based") return t("jusqu'à {amount}", { amount: formatMoney(rule.value) });
  return formatMoney(rule.value);
}

function conditionsText(rule) {
  const parts = [];
  if (rule.min_attendance_pct !== null) parts.push(t("assiduité ≥ {pct} %", { pct: Number(rule.min_attendance_pct) }));
  if (rule.min_seniority_months > 0) parts.push(t("ancienneté ≥ {months} mois", { months: rule.min_seniority_months }));
  return parts.length ? parts.join(", ") : t("aucune");
}

const columns = [
  { key: "name", header: "Règle", sub: (r) => t(r.rule_type_label) },
  { key: "value", header: "Montant", render: valueText },
  { key: "conditions", header: "Conditions", render: conditionsText },
  { key: "role_name", header: "Rôle", format: (name) => t(name ?? "Tous") },
  { key: "is_active", header: "Statut", render: (r) => <ActiveBadge value={r.is_active} on="Active" off="Inactive" /> },
];

function ruleFields(roles) {
  return [
    { name: "name", label: "Nom", required: true, maxLength: 150, full: true },
    {
      name: "rule_type",
      label: "Type de calcul",
      type: "select",
      emptyLabel: false,
      defaultValue: "fixed",
      full: true,
      options: Object.entries(RULE_TYPES).map(([value, type]) => ({ value, label: type.label })),
      hint: (v) => RULE_TYPES[v.rule_type]?.hint,
    },
    { name: "value", label: (v) => RULE_TYPES[v.rule_type]?.valueLabel ?? "Valeur", type: "number", min: 0, step: "0.01", required: true },
    { name: "min_attendance_pct", label: "Assiduité minimale (%)", type: "number", min: 0, max: 100, step: "0.1", nullable: true, hint: "Vide : aucune exigence." },
    { name: "min_seniority_months", label: "Ancienneté minimale (mois)", type: "number", min: 0, step: 1, numeric: true, required: true, defaultValue: "0", hint: "Calculée au 31 décembre." },
    { name: "role", label: "Rôle concerné", type: "select", numeric: true, nullable: true, emptyLabel: "Tous les employés", options: toOptions(roles), hint: "Employés dont le compte a ce rôle." },
    { name: "is_active", label: "Règle active (prise en compte au calcul des primes)", type: "checkbox", defaultValue: true },
  ];
}

export default function BonusRulesPage() {
  const roles = useItems(rolesApi.list, ROLE_OPTIONS);
  const fields = ruleFields(roles);

  return (
    <>
      <p className="section-hint">
        {t("Au calcul des primes annuelles (module Personnel), chaque employé reçoit la règle la plus avantageuse parmi les règles actives dont il remplit les conditions.")}
      </p>
      <CrudPage
        api={bonusRulesApi}
        module="settings"
        columns={columns}
        params={{ page_size: 200, ordering: "name" }}
        createForm={{ label: "Nouvelle règle", title: "Nouvelle règle de prime", fields }}
        editForm={(rule) => ({ title: "Modifier la règle", fields, initialValues: rule })}
        deleteConfirm={(rule) => t("Supprimer la règle « {name} » ? Les primes déjà calculées sont conservées.", { name: rule.name })}
        empty="Aucune règle de prime. Sans règle active, aucune prime n'est calculée."
      />
    </>
  );
}
