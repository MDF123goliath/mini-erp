import { t } from "../i18n/index.js";

export default function Pagination({ page, count, pageSize = 20, onChange }) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  const label = t(count > 1 ? "{count} résultats" : "{count} résultat", { count });
  if (count <= pageSize) return <p className="pagination__info">{label}</p>;

  return (
    <nav className="pagination" aria-label={t("Pagination")}>
      <span className="pagination__info">
        {t("Page {page} sur {pages}", { page, pages })} ({label})
      </span>
      <button
        type="button"
        className="btn btn--small"
        disabled={page <= 1}
        onClick={() => onChange(page - 1)}
      >
        {t("Précédent")}
      </button>
      <button
        type="button"
        className="btn btn--small"
        disabled={page >= pages}
        onClick={() => onChange(page + 1)}
      >
        {t("Suivant")}
      </button>
    </nav>
  );
}
