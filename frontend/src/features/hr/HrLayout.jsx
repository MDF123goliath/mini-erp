import { Outlet } from "react-router-dom";

import "../../components/ui.css";
import { useAuth } from "../auth/AuthContext.jsx";
import "./hr.css";
import { t } from "../../i18n/index.js";

export default function HrLayout() {
  const { user } = useAuth();
  const label = user.modules.find((m) => m.key === "hr")?.label ?? "Personnel";

  return (
    <>
      <h1 className="title">{t(label)}</h1>
      <p className="subtitle">{t("Employés, présences, sanctions, congés payés et primes annuelles.")}</p>

      <Outlet />
    </>
  );
}
