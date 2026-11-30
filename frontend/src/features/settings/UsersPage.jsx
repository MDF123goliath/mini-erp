import { loginAttemptsApi } from "../../api/auth.js";
import { ROLE_OPTIONS, rolesApi, usersApi } from "../../api/settings.js";
import ActionButton from "../../components/ActionButton.jsx";
import Badge, { ActiveBadge } from "../../components/Badge.jsx";
import CrudPage from "../../components/CrudPage.jsx";
import { toOptions } from "../../components/options.js";
import { useItems } from "../../hooks/useList.js";
import { formatDateTime } from "../../utils/format.js";
import { useAuth } from "../auth/AuthContext.jsx";
import { t } from "../../i18n/index.js";

const ATTEMPT_STATUS = {
  locked: ["Bloquée", "badge badge--danger"],
  watching: ["Sous surveillance", "badge badge--warn"],
};

// Création : mot de passe obligatoire. Modification : facultatif, et on ne touche pas à son propre rôle ni à son activation.
function userFields({ roles, editing, isSelf }) {
  return [
    { name: "first_name", label: "Prénom" },
    { name: "last_name", label: "Nom" },
    { name: "username", label: "Identifiant", required: true, maxLength: 150, autoComplete: "off" },
    { name: "email", label: "E-mail", type: "email", required: true },
    {
      name: "role",
      label: "Rôle",
      type: "select",
      numeric: true,
      required: true,
      full: true,
      disabled: isSelf,
      options: toOptions(roles, (r) => (r.is_active ? r.name : t("{name} (désactivé)", { name: r.name }))),
      hint: isSelf ? "Vous ne pouvez pas changer votre propre rôle." : "Le rôle détermine les modules accessibles.",
    },
    {
      name: "password",
      label: editing ? "Nouveau mot de passe" : "Mot de passe",
      type: "password",
      required: !editing,
      autoComplete: "new-password",
      full: true,
      parse: (value) => value || undefined,
      hint: editing ? "Laisser vide pour le conserver. Le changer déconnecte l'utilisateur partout." : undefined,
    },
    { name: "is_active", label: "Compte actif (peut se connecter)", type: "checkbox", defaultValue: true, disabled: isSelf },
  ];
}

const attemptColumns = [
  { key: "ip_address", header: "Adresse IP" },
  { key: "failures", header: "Échecs", align: "end" },
  {
    key: "status",
    header: "Statut",
    render: (a) => <Badge map={ATTEMPT_STATUS} value={a.is_locked ? "locked" : "watching"} />,
  },
  {
    key: "locked_until",
    header: "Bloqué jusqu'à",
    format: formatDateTime,
    nowrap: true,
  },
  { key: "updated_at", header: "Dernière tentative", format: formatDateTime, nowrap: true },
];

export default function UsersPage() {
  const { user: me } = useAuth();
  const roles = useItems(rolesApi.list, ROLE_OPTIONS);

  const columns = [
    {
      key: "username",
      header: "Identifiant",
      render: (u) => (
        <>
          {u.username} {u.id === me.id && <span className="badge">{t("Vous")}</span>}
        </>
      ),
      sub: (u) => u.email,
    },
    { key: "full_name", header: "Nom" },
    { key: "role", header: "Rôle", accessor: (u) => u.role?.name },
    { key: "last_login", header: "Dernière connexion", format: formatDateTime },
    { key: "is_active", header: "Statut", render: (u) => <ActiveBadge value={u.is_active} /> },
  ];

  return (
    <>
      <CrudPage
        api={usersApi}
        module="settings"
        columns={columns}
        filters={[
          { name: "search", label: "Rechercher", placeholder: "Identifiant, nom ou e-mail" },
          { name: "role", label: "Rôle", type: "select", options: toOptions(roles) },
          { name: "is_active", label: "Statut", type: "select", options: [{ value: "true", label: "Actifs" }, { value: "false", label: "Désactivés" }] },
        ]}
        createForm={{ label: "Nouvel utilisateur", fields: userFields({ roles }) }}
        editForm={(account) => ({
          title: t("Modifier {name}", { name: account.username }),
          fields: userFields({ roles, editing: true, isSelf: account.id === me.id }),
          initialValues: { ...account, role: account.role?.id },
        })}
        emptyFiltered="Aucun utilisateur ne correspond à ces filtres."
      >
        <p className="section-hint" style={{ marginTop: "1rem" }}>
          {t("Les comptes ne se suppriment pas : on les désactive. Il doit toujours rester un administrateur actif.")}
        </p>
      </CrudPage>

      <h2 className="section-title">{t("Adresses IP bloquées")}</h2>
      <p className="section-hint">
        {t("Après 3 tentatives de connexion échouées, l'adresse IP est bloquée automatiquement.")}
      </p>
      <CrudPage
        api={loginAttemptsApi}
        module="settings"
        columns={attemptColumns}
        filters={[
          { name: "search", label: "Rechercher", placeholder: "Adresse IP" },
          { name: "locked", label: "Bloquées uniquement", type: "checkbox" },
        ]}
        rowActions={(attempt, { reload, canWrite, setActionError }) =>
          canWrite && (
            <ActionButton
              variant="link"
              confirm={t("Débloquer l'adresse IP {ip} ?", { ip: attempt.ip_address })}
              onAction={() => loginAttemptsApi.unlock(attempt.id)}
              onDone={reload}
              onError={setActionError}
            >
              Débloquer
            </ActionButton>
          )
        }
        empty="Aucune tentative suspecte enregistrée."
        emptyFiltered="Aucune adresse IP ne correspond à ces filtres."
      />
    </>
  );
}