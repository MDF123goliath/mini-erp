import { auditApi } from "../../api/audit.js";
import Badge from "../../components/Badge.jsx";
import CrudPage from "../../components/CrudPage.jsx";
import ModalButton from "../../components/ModalButton.jsx";
import { formatDateTime } from "../../utils/format.js";
import { t } from "../../i18n/index.js";
import { ACTION_BADGES, FIELD_LABELS, MODEL_LABELS } from "./auditLabels.js";

const modelLabel = (label) => t(MODEL_LABELS[label] ?? label);

const MODEL_OPTIONS = Object.entries(MODEL_LABELS)
  .map(([value, label]) => ({ value, label }))
  .sort((a, b) => a.label.localeCompare(b.label, "fr"));

const ACTION_OPTIONS = Object.entries(ACTION_BADGES).map(([value, [label]]) => ({ value, label }));

const filters = [
  { name: "search", label: "Rechercher", placeholder: "Utilisateur ou élément", className: "field--grow" },
  { name: "model_label", label: "Type d'élément", type: "select", options: MODEL_OPTIONS },
  { name: "action", label: "Action", type: "select", options: ACTION_OPTIONS },
  { name: "date_from", label: "Du", type: "date" },
  { name: "date_to", label: "Au", type: "date" },
];

const columns = [
  { key: "timestamp", header: "Date", format: formatDateTime, nowrap: true },
  { key: "actor_name", header: "Utilisateur" },
  { key: "action", header: "Action", render: (entry) => <Badge map={ACTION_BADGES} value={entry.action} /> },
  {
    key: "element",
    header: "Élément",
    accessor: (entry) => modelLabel(entry.model_label),
    sub: (entry) => entry.object_repr,
  },
  { key: "ip_address", header: "Adresse IP", nowrap: true },
];

// Valeur lisible : vide, oui/non, objet JSON ou texte.
function displayValue(value) {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return t(value ? "Oui" : "Non");
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function ChangeDetails({ entry }) {
  const rows = Object.entries(entry.changes ?? {});
  return (
    <>
      <p className="summary">
        <span>
          <strong>{entry.actor_name || t("Système")}</strong>
        </span>
        <span>{formatDateTime(entry.timestamp)}</span>
        <span>
          {modelLabel(entry.model_label)} : {entry.object_repr}
        </span>
      </p>
      {rows.length === 0 ? (
        <p className="empty">{t("Aucun détail enregistré.")}</p>
      ) : (
        <div className="table-wrap">
          <table className="table audit-changes">
            <thead>
              <tr>
                <th>{t("Champ")}</th>
                <th>{t("Avant")}</th>
                <th>{t("Après")}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(([field, change]) => (
                <tr key={field}>
                  <td>{t(FIELD_LABELS[field] ?? field)}</td>
                  <td className="audit-old">{displayValue(change.old)}</td>
                  <td className="audit-new">{displayValue(change.new)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

export default function AuditPage() {
  return (
    <>
      <h2 className="section-title">{t("Journal d'audit")}</h2>
      <p className="section-hint">{t("Qui a créé, modifié ou supprimé quoi, et quand. Le journal ne peut être ni modifié ni effacé.")}</p>
      <CrudPage
        api={auditApi}
        module="settings"
        columns={columns}
        filters={filters}
        params={{ ordering: "-timestamp" }}
        empty="Aucune action enregistrée pour le moment."
        emptyFiltered="Aucune action ne correspond à ces filtres."
        rowActions={(entry) => (
          <ModalButton label="Détails" title="Détails du changement" variant="link" wide>
            <ChangeDetails entry={entry} />
          </ModalButton>
        )}
      />
    </>
  );
}
