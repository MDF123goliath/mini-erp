import { MODULES } from "../config/modules.js";
import { useAuth } from "../features/auth/AuthContext.jsx";
import { t } from "../i18n/index.js";

export default function ModulePlaceholder({ moduleKey }) {
  const { user } = useAuth();
  const info = MODULES[moduleKey];
  const label = user.modules.find((m) => m.key === moduleKey)?.label;

  return (
    <>
      <h1 className="title">{t(label)}</h1>
      <p className="subtitle">{t(info.summary)}</p>

      <section className="panel">
        <h2 className="panel__title">{t("Ce module n'est pas encore développé")}</h2>
        <p>{t("Il contiendra :")}</p>
        <ul className="plain-list">
          {info.planned.map((item) => (
            <li key={item}>{t(item)}</li>
          ))}
        </ul>
      </section>
    </>
  );
}
