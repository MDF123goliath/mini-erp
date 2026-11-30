import { useMemo, useState } from "react";

import { attendanceApi, EMPLOYEE_OPTIONS, employeesApi } from "../../api/hr.js";
import ActionButton from "../../components/ActionButton.jsx";
import Badge from "../../components/Badge.jsx";
import DataTable from "../../components/DataTable.jsx";
import FilterBar from "../../components/FilterBar.jsx";
import FormButton from "../../components/FormButton.jsx";
import SegmentedControl from "../../components/SegmentedControl.jsx";
import { useList } from "../../hooks/useList.js";
import { getLocale, t } from "../../i18n/index.js";
import { formatPercent, formatTime, todayISO } from "../../utils/format.js";
import { useAuth } from "../auth/AuthContext.jsx";
import { ATTENDANCE_STATUS } from "./badges.jsx";

const ALL_ROWS = { page_size: 200 };
const MONTHS = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"];

const attendanceFields = [
  { name: "check_in", label: "Arrivée", type: "time", nullable: true },
  { name: "check_out", label: "Départ", type: "time", nullable: true },
  {
    name: "status",
    label: "Statut",
    type: "select",
    emptyLabel: "Automatique",
    full: true,
    options: [{ value: "present", label: "Présent (retard excusé)" }, { value: "absent", label: "Absent" }],
    hint: "Automatique : présent ou en retard selon l'emploi du temps et l'heure d'arrivée.",
    parse: (value) => value || undefined,
  },
  { name: "note", label: "Note", full: true },
];

const initialFor = (record) =>
  record && {
    check_in: record.check_in?.slice(0, 5),
    check_out: record.check_out?.slice(0, 5),
    note: record.note,
    // Un statut « manuel » n'existe que sans heure d'arrivée (présent excusé ou absent).
    status: ["present", "absent"].includes(record.status) && !record.check_in ? record.status : "",
  };

function DailyView({ canWrite, canDelete }) {
  const [filters, setFilters] = useState({ date: todayISO() });
  const date = filters.date || todayISO();

  const employees = useList(employeesApi.list, EMPLOYEE_OPTIONS);
  const dayParams = useMemo(() => ({ ...ALL_ROWS, date }), [date]);
  const attendance = useList(attendanceApi.list, dayParams);
  const byEmployee = new Map((attendance.data?.results ?? []).map((a) => [a.employee, a]));

  const columns = [
    { key: "employee", header: "Employé", accessor: (e) => e.full_name, sub: (e) => e.matricule },
    { key: "check_in", header: "Arrivée", accessor: (e) => formatTime(byEmployee.get(e.id)?.check_in) },
    { key: "check_out", header: "Départ", accessor: (e) => formatTime(byEmployee.get(e.id)?.check_out) },
    {
      key: "status",
      header: "Statut",
      render: (e) => {
        const record = byEmployee.get(e.id);
        return record ? <Badge map={ATTENDANCE_STATUS} value={record.status} /> : t("Non saisi");
      },
    },
    { key: "late", header: "Retard", align: "end", render: (e) => (byEmployee.get(e.id)?.late_minutes ? t("{n} min", { n: byEmployee.get(e.id).late_minutes }) : "—") },
    { key: "note", header: "Note", className: "cell-text", accessor: (e) => byEmployee.get(e.id)?.note },
  ];

  const actions = canWrite
    ? (employee) => {
        const record = byEmployee.get(employee.id);
        // Congés et mises à pied sont posés automatiquement : pas de saisie manuelle.
        if (record && ["leave", "suspended"].includes(record.status)) return null;
        return (
          <FormButton
            variant="link"
            label={record ? "Modifier" : "Saisir"}
            title={`${employee.full_name} · ${new Date(`${date}T00:00:00`).toLocaleDateString(getLocale())}`}
            fields={attendanceFields}
            initialValues={initialFor(record)}
            onSubmit={(values) => (record ? attendanceApi.update(record.id, values) : attendanceApi.create({ employee: employee.id, date, ...values }))}
            onSaved={attendance.reload}
            footer={
              record && canDelete
                ? ({ close, setErrors }) => (
                    <>
                      <span className="spacer" />
                      <ActionButton
                        variant="danger"
                        confirm="Supprimer cette présence ?"
                        onAction={() => attendanceApi.remove(record.id)}
                        onDone={() => {
                          close();
                          attendance.reload();
                        }}
                        onError={(message) => setErrors(message ? [message] : [])}
                      >
                        {t("Supprimer")}
                      </ActionButton>
                    </>
                  )
                : undefined
            }
          />
        );
      }
    : undefined;

  return (
    <>
      <FilterBar
        filters={[{ name: "date", label: "Jour", type: "date" }]}
        values={filters}
        onChange={(name, value) => value && setFilters({ ...filters, [name]: value })}
      />
      <DataTable
        columns={columns}
        rows={employees.data?.results ?? []}
        loading={employees.loading}
        error={[employees.error, attendance.error].filter(Boolean)}
        empty="Aucun employé actif. Ajoutez des employés dans l'onglet Employés."
        actions={actions}
      />
    </>
  );
}

function SummaryView() {
  const now = new Date();
  const [filters, setFilters] = useState({ year: now.getFullYear(), month: String(now.getMonth() + 1) });
  const params = useMemo(() => ({ year: filters.year, month: filters.month || undefined }), [filters]);
  const { data, loading, error } = useList(attendanceApi.summary, params);
  const rows = data?.results ?? [];
  const ranked = rows.filter((r) => r.attendance_rate !== null);
  const best = ranked[0]?.employee;
  const worst = ranked.length > 1 ? ranked[ranked.length - 1].employee : null;

  const columns = [
    {
      key: "employee",
      header: "Employé",
      render: (r) => (
        <>
          {r.employee_name}
          {r.employee === best && <span className="badge badge--ok">{t("Le plus assidu")}</span>}{" "}
          {r.employee === worst && <span className="badge badge--warn">{t("Le moins assidu")}</span>}
        </>
      ),
      sub: (r) => r.matricule,
    },
    { key: "expected_days", header: "Jours attendus", align: "end" },
    { key: "present_days", header: "Présent", align: "end" },
    { key: "late_days", header: "Retards", align: "end" },
    { key: "leave_days", header: "Congés", align: "end" },
    { key: "suspended_days", header: "Mis à pied", align: "end" },
    { key: "absent_days", header: "Absences", align: "end" },
    {
      key: "attendance_rate",
      header: "Assiduité",
      align: "end",
      render: (r) => (
        <span className="rate">
          <span className="rate__bar" aria-hidden="true">
            <span style={{ width: `${r.attendance_rate ?? 0}%` }} />
          </span>
          {formatPercent(r.attendance_rate)}
        </span>
      ),
    },
  ];

  return (
    <>
      <FilterBar
        filters={[
          { name: "year", label: "Année", type: "number", min: 2000, max: 2100 },
          { name: "month", label: "Période", type: "select", emptyLabel: "Toute l'année", options: MONTHS.map((label, i) => ({ value: String(i + 1), label })) },
        ]}
        values={filters}
        onChange={(name, value) => (name !== "year" || value) && setFilters({ ...filters, [name]: value })}
      />
      <p className="subtitle" style={{ marginBottom: "1rem" }}>
        {t("Les jours ouvrés sans présence saisie comptent comme des absences ; les congés approuvés ne comptent pas.")}
      </p>
      <DataTable columns={columns} rows={rows} rowKey="employee" loading={loading} error={error} empty="Aucun employé sur cette période." />
    </>
  );
}

export default function AttendancePage() {
  const { hasModule } = useAuth();
  const [view, setView] = useState("daily");

  return (
    <>
      <SegmentedControl
        options={[{ value: "daily", label: "Saisie du jour" }, { value: "summary", label: "Synthèse" }]}
        value={view}
        onChange={setView}
      />
      {view === "daily" ? (
        <DailyView canWrite={hasModule("hr", "write")} canDelete={hasModule("hr", "delete")} />
      ) : (
        <SummaryView />
      )}
    </>
  );
}
