import { Outlet } from "react-router-dom";

import "../../components/ui.css";
import { useAuth } from "../auth/AuthContext.jsx";
import "./settings.css";
import { t } from "../../i18n/index.js";

export default function SettingsLayout() {
  const { user } = useAuth();
  const label = user.modules.find((m) => m.key === "settings")?.label ?? "Configuration";

  return (
    <>
      <h1 className="title">{t(label)}</h1>
      <p className="subtitle">{t("Comptes, droits d'accès, horaires de l'entreprise et règles de prime.")}</p>

      <Outlet />
    </>
  );
}
