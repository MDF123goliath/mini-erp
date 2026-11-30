import { t } from "../i18n/index.js";

/**
 * Pastille de statut. map : { valeur: [libellé, classe CSS] } ; une valeur inconnue s'affiche telle quelle.
 *   <Badge map={LEAVE_STATUS} value={leave.status} />
 */
export default function Badge({ map, value }) {
  const [label, className] = map[value] ?? [value, "badge"];
  return <span className={className}>{t(label)}</span>;
}

/** Actif / Désactivé (ou libellés au choix). */
export function ActiveBadge({ value, on = "Actif", off = "Désactivé" }) {
  return <span className={value ? "badge badge--ok" : "badge badge--muted"}>{t(value ? on : off)}</span>;
}
