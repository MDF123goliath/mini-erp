import { EMPLOYEE_OPTIONS, employeesApi, sanctionsApi } from "../../api/hr.js";
import CrudPage from "../../components/CrudPage.jsx";
import Badge from "../../components/Badge.jsx";
import { optionsFromMap, toOptions } from "../../components/options.js";
import { useItems } from "../../hooks/useList.js";
import { formatDate, todayISO } from "../../utils/format.js";
import { SANCTION_TYPE } from "./badges.jsx";
import { t } from "../../i18n/index.js";

const columns = [
  { key: "start_date", header: "Date", format: formatDate, sub: (s) => (s.end_date ? t("au {date}", { date: formatDate(s.end_date) }) : null) },
  { key: "employee_name", header: "Employé", sub: (s) => s.matricule },
  { key: "sanction_type", header: "Type", render: (s) => <Badge map={SANCTION_TYPE} value={s.sanction_type} /> },
  { key: "reason", header: "Motif", className: "cell-text" },
  { key: "issued_by_name", header: "Décidée par" },
];

function sanctionFields(employees) {
  return [
    { name: "employee", label: "Employé", type: "select", numeric: true, required: true, full: true, options: toOptions(employees, (e) => `${e.full_name} (${e.matricule})`) },
    { name: "sanction_type", label: "Type de sanction", type: "select", emptyLabel: false, defaultValue: "warning", options: optionsFromMap(SANCTION_TYPE) },
    { name: "start_date", label: (v) => (v.sanction_type === "dismissal" ? "Date d'effet" : "Début"), type: "date", required: true, defaultValue: todayISO() },
    {
      name: "end_date",
      label: "Fin de la mise à pied",
      type: "date",
      required: true,
      full: true,
      showIf: (v) => v.sanction_type === "suspension",
      min: (v) => v.start_date,
    },
    { name: "reason", label: "Motif", type: "textarea", rows: 3, required: true },
  ];
}

const notices = (values) => (
  <>
    {values.sanction_type === "suspension" && (
      <p className="notice">
        {t("Pendant la mise à pied, l'employé est marqué « mis à pied » dans les présences et ne peut pas poser de congé.")}
      </p>
    )}
    {values.sanction_type === "dismissal" && (
      <p className="notice notice--danger">
        {t("Le renvoi est définitif : l'employé est clôturé, son compte de connexion est désactivé et ses demandes de congé à venir sont annulées.")}
      </p>
    )}
  </>
);

export default function SanctionsPage() {
  const employees = useItems(employeesApi.list, EMPLOYEE_OPTIONS);

  return (
    <CrudPage
      api={sanctionsApi}
      module="hr"
      columns={columns}
      filters={[
        { name: "search", label: "Rechercher", placeholder: "Employé ou motif" },
        { name: "sanction_type", label: "Type", type: "select", options: optionsFromMap(SANCTION_TYPE) },
      ]}
      createForm={{
        label: "Nouvelle sanction",
        fields: sanctionFields(employees),
        children: notices,
        submitLabel: "Enregistrer la sanction",
        submitVariant: (v) => (v.sanction_type === "dismissal" ? "danger" : "primary"),
        confirmBeforeSubmit: (v) =>
          v.sanction_type === "dismissal"
            ? t("Renvoyer {name} ? Cette décision est définitive.", { name: employees.find((e) => e.id === Number(v.employee))?.full_name ?? t("cet employé") })
            : undefined,
      }}
      empty="Aucune sanction enregistrée."
      emptyFiltered="Aucune sanction ne correspond à ces filtres."
    >
      <p className="subtitle" style={{ marginTop: "1rem" }}>
        {t("Les sanctions forment un historique : elles ne se modifient pas et ne se suppriment pas.")}
      </p>
    </CrudPage>
  );
}
