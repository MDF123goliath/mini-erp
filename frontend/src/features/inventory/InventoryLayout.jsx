import { Outlet } from "react-router-dom";

import "../../components/ui.css";
import { useAuth } from "../auth/AuthContext.jsx";
import { t } from "../../i18n/index.js";

export default function InventoryLayout() {
  const { user } = useAuth();
  const label = user.modules.find((m) => m.key === "inventory")?.label ?? "Articles";

  return (
    <>
      <h1 className="title">{t(label)}</h1>
      <p className="subtitle">{t("Catalogue, fournisseurs, livraisons et niveaux de stock.")}</p>

      <Outlet />
    </>
  );
}
