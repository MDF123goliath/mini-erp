import { employeesApi } from "../../api/hr.js";
import Badge from "../../components/Badge.jsx";
import CrudPage from "../../components/CrudPage.jsx";
import { optionsFromMap } from "../../components/options.js";
import { useItems } from "../../hooks/useList.js";
import { formatDate, formatMoney } from "../../utils/format.js";
import { EMPLOYEE_STATUS } from "./badges.jsx";
import { t } from "../../i18n/index.js";
import FormButton from "../../components/FormButton.jsx";

const columns = [
  { key: "matricule", header: "Matricule" },
  { key: "full_name", header: "Nom", sub: (e) => e.phone },
  {
    key: "hire_date",
    header: "Embauche",
    format: formatDate,
    sub: (e) => (e.dismissal_date ? t("Départ le {date}", { date: formatDate(e.dismissal_date) }) : null),
  },
  { key: "base_salary", header: "Salaire de base", align: "end", format: formatMoney },
  { key: "username", header: "Compte" },
  { key: "current_status", header: "Statut", render: (e) => <Badge map={EMPLOYEE_STATUS} value={e.current_status} /> },
];

const MONTHS = [
  "Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
  "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre",
];

const payslipFields = [
  { name: "year", label: "Année", type: "number", min: 2000, max: 2100, numeric: true, required: true, defaultValue: new Date().getFullYear() },
  {
    name: "month",
    label: "Mois",
    type: "select",
    numeric: true,
    required: true,
    emptyLabel: false,
    defaultValue: String(new Date().getMonth() + 1),
    options: MONTHS.map((label, i) => ({ value: String(i + 1), label })),
  },
];

// Comptes disponibles + celui déjà rattaché à l'employé modifié.
function employeeFields(users, employee) {
  const options = users.map((u) => ({ value: u.id, label: `${u.username} (${u.role_name ?? t("sans rôle")})` }));
  if (employee?.user) options.unshift({ value: employee.user, label: employee.username });

  return [
    { name: "first_name", label: "Prénom", required: true, maxLength: 100 },
    { name: "last_name", label: "Nom", required: true, maxLength: 100 },
    { name: "hire_date", label: "Date d'embauche", type: "date", required: true },
    { name: "base_salary", label: "Salaire de base", type: "number", min: 0, step: "0.01", required: true },
    { name: "phone", label: "Téléphone", maxLength: 30 },
    employee
      ? { name: "matricule", label: "Matricule", disabled: true, omit: true, hint: "Le matricule ne peut pas être modifié." }
      : { name: "matricule", label: "Matricule", maxLength: 30, hint: "Laisser vide pour le générer." },
    {
      name: "user",
      label: "Compte de connexion",
      type: "select",
      numeric: true,
      nullable: true,
      emptyLabel: "Aucun",
      options,
      full: true,
      hint: "Facultatif : un employé n'a pas forcément accès à l'application.",
    },
    { name: "address", label: "Adresse", type: "textarea" },
  ];
}

export default function EmployeesPage() {
  const users = useItems(employeesApi.availableUsers, {});

  return (
    <CrudPage
      api={employeesApi}
      module="hr"
      columns={columns}
      filters={[
        { name: "search", label: "Rechercher", placeholder: "Nom ou matricule" },
        { name: "current_status", label: "Statut", type: "select", options: optionsFromMap(EMPLOYEE_STATUS) },
      ]}
      params={{ ordering: "last_name" }}
      createForm={{ label: "Nouvel employé", fields: employeeFields(users) }}
      editForm={(employee) => ({
        title: t("Modifier {name}", { name: employee.full_name }),
        fields: employeeFields(users, employee),
        initialValues: employee,
      })}
      editable={(employee) => employee.status === "active"}
      empty="Aucun employé pour le moment. Ajoutez le premier avec « Nouvel employé »."
      emptyFiltered="Aucun employé ne correspond à ces filtres."
      rowActions={(employee) => (
        <FormButton
          variant="link"
          label="Fiche de paie"
          title={t("Fiche de paie : {name}", { name: employee.full_name })}
          fields={payslipFields}
          submitLabel="Télécharger le PDF"
          onSubmit={({ year, month }) => employeesApi.downloadPayslip(employee, year, month)}
        />
      )}
    />
  );
}
