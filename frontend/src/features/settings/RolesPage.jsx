import { rolesApi } from "../../api/settings.js";
import { ActiveBadge } from "../../components/Badge.jsx";
import CrudPage from "../../components/CrudPage.jsx";
import { t } from "../../i18n/index.js";

const MODULE_LABELS = [
  ["inventory", "Articles"],
  ["sales", "Ventes"],
  ["hr", "Personnel"],
  ["settings", "Configuration"],
  ["dashboard", "Tableau de bord"],
];

const blankMatrix = () =>
  MODULE_LABELS.map(([module, label]) => ({ module, label, can_read: false, can_write: false, can_delete: false }));

const levelLabel = (p) => t(p.can_delete ? "complet" : p.can_write ? "écriture" : "lecture");
const FIELD_LEVEL = { can_read: "lecture", can_write: "écriture", can_delete: "suppression" };

/** Matrice de droits (champ personnalisé du formulaire). Écrire ou supprimer suppose lire. */
function PermissionsMatrix({ value, onChange, disabled }) {
  const toggle = (module, field, checked) =>
    onChange(
      value.map((p) => {
        if (p.module !== module) return p;
        const next = { ...p, [field]: checked };
        if (field === "can_read" && !checked) return { ...next, can_write: false, can_delete: false };
        if (field !== "can_read" && checked) return { ...next, can_read: true };
        return next;
      }),
    );

  return (
    <table className="matrix">
      <thead>
        <tr>
          <th>{t("Module")}</th>
          <th>{t("Lecture")}</th>
          <th>{t("Écriture")}</th>
          <th>{t("Suppression")}</th>
        </tr>
      </thead>
      <tbody>
        {value.map((p) => (
          <tr key={p.module}>
            <td>{t(p.label)}</td>
            {["can_read", "can_write", "can_delete"].map((field) => (
              <td key={field}>
                <input
                  type="checkbox"
                  checked={p[field]}
                  disabled={disabled}
                  onChange={(e) => toggle(p.module, field, e.target.checked)}
                  aria-label={`${t(p.label)} : ${t(FIELD_LEVEL[field])}`}
                />
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const fields = [
  { name: "name", label: "Nom", required: true, maxLength: 100 },
  { name: "description", label: "Description" },
  {
    name: "permissions",
    type: "custom",
    emptyValue: blankMatrix(),
    parse: (matrix) => matrix.map(({ module, can_read, can_write, can_delete }) => ({ module, can_read, can_write, can_delete })),
    render: (props) => <PermissionsMatrix {...props} />,
  },
  { name: "is_active", label: "Rôle actif (les comptes d'un rôle désactivé ne peuvent plus se connecter)", type: "checkbox", defaultValue: true },
];

// Fonction (et non constante) : le texte doit suivre la langue choisie.
const hint = () => (
  <p className="field__hint" style={{ marginBottom: "1rem" }}>
    {t("L'écriture couvre la création, la modification et les actions (réceptionner, approuver, encaisser…). Les droits s'appliquent tout de suite côté serveur ; le menu des utilisateurs se met à jour à leur prochaine connexion.")}
  </p>
);

const columns = [
  {
    key: "name",
    header: "Rôle",
    render: (r) => (
      <>
        {r.name} {r.is_system && <span className="badge">{t("Système")}</span>}
      </>
    ),
    sub: (r) => r.description,
  },
  { key: "users_count", header: "Utilisateurs", align: "end" },
  {
    key: "access",
    header: "Accès",
    render: (r) => (
      <span className="access-list">
        {r.permissions
          .filter((p) => p.can_read)
          .map((p) => (
            <span key={p.module} className="badge badge--muted">
              {t(p.label)} · {levelLabel(p)}
            </span>
          ))}
      </span>
    ),
  },
  { key: "is_active", header: "Statut", render: (r) => <ActiveBadge value={r.is_active} /> },
];

export default function RolesPage() {
  return (
    <CrudPage
      api={rolesApi}
      module="settings"
      columns={columns}
      params={{ page_size: 200, ordering: "name" }}
      createForm={{ label: "Nouveau rôle", wide: true, fields, children: hint }}
      editForm={(role) => ({ title: t("Modifier le rôle {name}", { name: role.name }), wide: true, fields, initialValues: role, children: hint })}
      editable={(role) => !role.is_system}
      deletable={(role) => !role.is_system}
      deleteConfirm={(role) => t("Supprimer le rôle « {name} » ?", { name: role.name })}
      empty="Aucun rôle."
    >
      <p className="section-hint" style={{ marginTop: "1rem" }}>
        {t("Le rôle Admin est un rôle système : il garde tous les droits et ne peut être ni modifié ni supprimé. Un rôle encore attribué à des comptes ne peut pas être supprimé.")}
      </p>
    </CrudPage>
  );
}

