import { useEffect, useState } from "react";

import { apiErrors } from "../../api/errors.js";
import { holidaysApi, scheduleApi } from "../../api/settings.js";
import Button from "../../components/Button.jsx";
import CrudPage from "../../components/CrudPage.jsx";
import DataTable from "../../components/DataTable.jsx";
import { useList } from "../../hooks/useList.js";
import { formatDate } from "../../utils/format.js";
import { useAuth } from "../auth/AuthContext.jsx";
import { t } from "../../i18n/index.js";

const SCHEDULE_PARAMS = { page_size: 20 };
const CELL_LABEL = { start_time: "début", end_time: "fin", late_tolerance_min: "tolérance de retard (min)" };

function WeeklySchedule({ canWrite }) {
  const { data, loading, error, reload } = useList(scheduleApi.list, SCHEDULE_PARAMS);
  const [rows, setRows] = useState([]);
  const [errors, setErrors] = useState([]);
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (data) {
      setRows(
        data.results.map((r) => ({ ...r, start_time: r.start_time?.slice(0, 5) ?? "", end_time: r.end_time?.slice(0, 5) ?? "" })),
      );
    }
  }, [data]);

  const update = (id, field, value) => {
    setSaved(false);
    setRows(rows.map((r) => (r.id === id ? { ...r, [field]: value } : r)));
  };

  async function handleSave() {
    setErrors([]);
    setSaved(false);
    setSaving(true);
    try {
      for (const row of rows) {
        await scheduleApi.update(row.id, {
          is_working_day: row.is_working_day,
          start_time: row.is_working_day ? row.start_time : null,
          end_time: row.is_working_day ? row.end_time : null,
          late_tolerance_min: Number(row.late_tolerance_min),
        });
      }
      setSaved(true);
      reload();
    } catch (err) {
      setErrors(apiErrors(err));
    }
    setSaving(false);
  }

  const cell = (row, field, type) => (
    <input
      type={type}
      min={type === "number" ? 0 : undefined}
      value={row[field]}
      disabled={!canWrite || !row.is_working_day}
      onChange={(e) => update(row.id, field, e.target.value)}
      aria-label={`${t(row.weekday_label)} : ${t(CELL_LABEL[field])}`}
    />
  );

  const columns = [
    { key: "weekday_label", header: "Jour", format: (label) => t(label) },
    {
      key: "is_working_day",
      header: "Jour ouvré",
      render: (r) => (
        <input
          type="checkbox"
          checked={r.is_working_day}
          disabled={!canWrite}
          onChange={(e) => update(r.id, "is_working_day", e.target.checked)}
          aria-label={`${t(r.weekday_label)} : ${t("jour ouvré")}`}
        />
      ),
    },
    { key: "start_time", header: "Début", render: (r) => cell(r, "start_time", "time") },
    { key: "end_time", header: "Fin", render: (r) => cell(r, "end_time", "time") },
    { key: "late_tolerance_min", header: "Tolérance de retard (min)", render: (r) => cell(r, "late_tolerance_min", "number") },
  ];

  return (
    <>
      <h2 className="section-title">{t("Horaires de la semaine")}</h2>
      <p className="section-hint">
        {t("Ils servent à déduire les retards (au-delà de la tolérance) et à compter les jours ouvrés des congés.")}
      </p>
      {saved && (
        <p className="saved" role="status">
          {t("Horaires enregistrés.")}
        </p>
      )}
      <div className="schedule">
        <DataTable columns={columns} rows={rows} loading={loading} error={[error, ...errors].filter(Boolean)} empty="Emploi du temps introuvable." />
      </div>
      {canWrite && (
        <div className="form-actions">
          <Button variant="primary" onClick={handleSave} loading={saving} loadingLabel="Enregistrement…">
            {t("Enregistrer les horaires")}
          </Button>
        </div>
      )}
    </>
  );
}

const holidayFields = [
  { name: "date", label: "Date", type: "date", required: true },
  { name: "label", label: "Libellé", required: true, maxLength: 150 },
];

const holidayColumns = [
  { key: "date", header: "Date", format: formatDate },
  { key: "label", header: "Libellé" },
];

export default function SchedulePage() {
  const { hasModule } = useAuth();
  return (
    <>
      <WeeklySchedule canWrite={hasModule("settings", "write")} />
      <h2 className="section-title">{t("Jours fériés")}</h2>
      <p className="section-hint">{t("Ces jours ne comptent ni comme jours ouvrés (congés) ni comme absences.")}</p>
      <CrudPage
        api={holidaysApi}
        module="settings"
        columns={holidayColumns}
        filters={[{ name: "year", label: "Année", type: "number", min: 2000, max: 2100, defaultValue: new Date().getFullYear() }]}
        params={{ ordering: "date" }}
        createForm={{ label: "Ajouter un jour férié", fields: holidayFields }}
        deleteConfirm={(holiday) => t("Supprimer « {name} » ?", { name: holiday.label })}
        empty="Aucun jour férié enregistré pour cette année."
      />
    </>
  );
}
