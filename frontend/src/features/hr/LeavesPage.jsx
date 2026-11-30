import { useState } from "react";

import { EMPLOYEE_OPTIONS, employeesApi, leaveBalancesApi, leavesApi, leaveTypesApi } from "../../api/hr.js";
import ActionButton from "../../components/ActionButton.jsx";
import Badge from "../../components/Badge.jsx";
import CrudPage from "../../components/CrudPage.jsx";
import SegmentedControl from "../../components/SegmentedControl.jsx";
import { optionsFromMap, toOptions } from "../../components/options.js";
import { useItems } from "../../hooks/useList.js";
import { formatDate, todayISO } from "../../utils/format.js";
import { LEAVE_STATUS } from "./badges.jsx";
import { t } from "../../i18n/index.js";

const TYPE_PARAMS = { page_size: 200, ordering: "name" };

const requestColumns = [
  { key: "employee_name", header: "Employé", sub: (l) => l.matricule },
  { key: "leave_type_name", header: "Type" },
  { key: "period", header: "Période", render: (l) => t("{start} au {end}", { start: formatDate(l.start_date), end: formatDate(l.end_date) }), sub: (l) => l.reason },
  { key: "days_count", header: "Jours", align: "end" },
  {
    key: "status",
    header: "Statut",
    render: (l) => <Badge map={LEAVE_STATUS} value={l.status} />,
    sub: (l) => (l.decided_by_name ? t("par {name}", { name: l.decided_by_name }) : null),
  },
];

function leaveFields(employees, types) {
  return [
    { name: "employee", label: "Employé", type: "select", numeric: true, required: true, full: true, options: toOptions(employees, (e) => `${e.full_name} (${e.matricule})`) },
    {
      name: "leave_type",
      label: "Type de congé",
      type: "select",
      numeric: true,
      required: true,
      full: true,
      options: toOptions(types),
      hint: (v) => {
        const type = types.find((type) => type.id === Number(v.leave_type));
        if (!type) return undefined;
        if (type.days_per_year > 0) {
          return t(type.is_paid ? "{days} jours par an, payés." : "{days} jours par an.", { days: type.days_per_year });
        }
        return t(type.is_paid ? "Sans plafond annuel, payé." : "Sans plafond annuel, non payé.");
      },
    },
    { name: "start_date", label: "Du", type: "date", required: true, defaultValue: todayISO() },
    { name: "end_date", label: "Au", type: "date", required: true, defaultValue: todayISO(), min: (v) => v.start_date },
    { name: "reason", label: "Motif", full: true, hint: "Les jours ouvrés (hors week-ends et jours fériés) sont comptés automatiquement." },
  ];
}

function RequestsView() {
  const employees = useItems(employeesApi.list, EMPLOYEE_OPTIONS);
  const types = useItems(leaveTypesApi.list, TYPE_PARAMS);

  return (
    <CrudPage
      api={leavesApi}
      module="hr"
      columns={requestColumns}
      filters={[{ name: "status", label: "Statut", type: "select", options: optionsFromMap(LEAVE_STATUS) }]}
      createForm={{ label: "Nouvelle demande", title: "Nouvelle demande de congé", fields: leaveFields(employees, types), submitLabel: "Envoyer la demande" }}
      rowActions={(leave, { reload, canWrite, setActionError }) =>
        canWrite && (
          <>
            {leave.status === "pending" && (
              <>
                <ActionButton
                  confirm="Approuver cette demande ? Le solde sera débité et les jours marqués « en congé »."
                  onAction={() => leavesApi.approve(leave.id)}
                  onDone={reload}
                  onError={setActionError}
                >
                  {t("Approuver")}
                </ActionButton>
                <ActionButton onAction={() => leavesApi.reject(leave.id)} onDone={reload} onError={setActionError}>
                  {t("Refuser")}
                </ActionButton>
              </>
            )}
            {["pending", "approved"].includes(leave.status) && (
              <ActionButton
                variant="link-danger"
                confirm="Annuler cette demande ?"
                onAction={() => leavesApi.cancel(leave.id)}
                onDone={reload}
                onError={setActionError}
              >
                {t("Annuler")}
              </ActionButton>
            )}
          </>
        )
      }
      empty="Aucune demande de congé pour le moment."
      emptyFiltered="Aucune demande avec ce statut."
    />
  );
}

const balanceColumns = [
  { key: "employee_name", header: "Employé" },
  { key: "leave_type_name", header: "Type" },
  { key: "entitled_days", header: "Droits", align: "end", format: Number },
  { key: "used_days", header: "Pris", align: "end", format: Number },
  { key: "remaining_days", header: "Restant", align: "end", render: (b) => <strong>{Number(b.remaining_days)}</strong> },
];

function BalancesView() {
  return (
    <CrudPage
      api={leaveBalancesApi}
      module="hr"
      columns={balanceColumns}
      filters={[{ name: "year", label: "Année", type: "number", min: 2000, max: 2100, defaultValue: new Date().getFullYear() }]}
      empty="Aucun solde pour cette année. Un solde est créé à la première demande d'un employé pour un type de congé plafonné."
    />
  );
}

export default function LeavesPage() {
  const [view, setView] = useState("requests");

  return (
    <>
      <SegmentedControl
        options={[{ value: "requests", label: "Demandes" }, { value: "balances", label: "Soldes" }]}
        value={view}
        onChange={setView}
      />
      {view === "requests" ? <RequestsView /> : <BalancesView />}
    </>
  );
}
