import { Navigate, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "./AuthContext.jsx";
import { t } from "../../i18n/index.js";

export function RequireAuth() {
  const { isAuthenticated, loading } = useAuth();
  const location = useLocation();

  if (loading) return <p className="boot">{t("Chargement…")}</p>;
  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }
  return <Outlet />;
}

export function RequireModule({ module }) {
  const { hasModule } = useAuth();
  if (!hasModule(module, "read")) return <Navigate to="/forbidden" replace />;
  return <Outlet />;
}
