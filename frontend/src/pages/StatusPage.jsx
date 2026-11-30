import { Link } from "react-router-dom";
import { t, tx } from "../i18n/index.js";

export default function StatusPage({ title, message }) {
  return (
    <section className="panel">
      <h1 className="panel__title">{tx(title)}</h1>
      <p>{tx(message)}</p>
      <p>
        <Link to="/">{t("Retourner à l'accueil")}</Link>
      </p>
    </section>
  );
}
