import { Outlet } from "react-router-dom";

import "../../components/ui.css";
import { useAuth } from "../auth/AuthContext.jsx";
import { t } from "../../i18n/index.js";

export default function SalesLayout() {
  const { user } = useAuth();
  const label = user.modules.find((m) => m.key === "sales")?.label ?? "Ventes";

  return (
    <>
      <h1 className="title">{t(label)}</h1>
      <p className="subtitle">{t("Ventes, réservations, factures et encaissements.")}</p>

      <Outlet />
    </>
  );
}
