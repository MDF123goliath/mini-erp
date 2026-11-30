import { Link, NavLink, Outlet, useLocation } from "react-router-dom";

import { MODULES } from "../config/modules.js";
import { useAuth } from "../features/auth/AuthContext.jsx";
import { t } from "../i18n/index.js";
import Icon from "./Icon.jsx";
import LanguageSwitch from "./LanguageSwitch.jsx";

// Application courante d'après l'adresse (« /sales/invoices » -> sales), ou null sur l'accueil.
function currentModule(pathname) {
  const entry = Object.entries(MODULES).find(
    ([, m]) => pathname === m.path || pathname.startsWith(`${m.path}/`),
  );
  return entry ? { key: entry[0], ...entry[1] } : null;
}

export default function Layout() {
  const { user, logout } = useAuth();
  const { pathname } = useLocation();
  const current = currentModule(pathname);

  // Accueil (choix de l'application) : aucune barre de navigation.
  if (!current) {
    return (
      <main className="content content--home">
        <div className="home-bar">
          <p className="sidebar__brand">Mini&#8209;ERP</p>
          <div className="home-bar__actions">
            <LanguageSwitch />
            <button type="button" className="home-bar__logout" onClick={logout}>
              <Icon name="logout" /> {t("Se déconnecter")}
            </button>
          </div>
        </div>
        <Outlet />
      </main>
    );
  }

  // Dans une application : la barre ne montre que les sections de cette application.
  const label = user.modules.find((m) => m.key === current.key)?.label;

  return (
    <div className="shell">
      <aside className="sidebar">
        <p className="sidebar__brand">{t(label)}</p>

        <nav aria-label={t("Sections : {name}", { name: t(label) })}>
          <Link to="/" className="nav">
            <Icon name="home" /> {t("Toutes les applications")}
          </Link>
          {current.sections?.map(([path, text]) => (
            <NavLink key={path} to={`${current.path}/${path}`} className="nav">
              {t(text)}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar__user">
          <div className="sidebar__tools">
            <LanguageSwitch />
          </div>
          <p className="sidebar__name">{user.full_name}</p>
          <p className="sidebar__role">{user.role?.name}</p>
          <button type="button" className="nav nav--button" onClick={logout}>
            <Icon name="logout" /> {t("Se déconnecter")}
          </button>
        </div>
      </aside>

      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
