import { getLocale } from "../i18n/index.js";

// Noms des mois dans la langue choisie (calculés à l'affichage, pas à l'import).
export const monthNames = (month) =>
  Array.from({ length: 12 }, (_, i) => new Intl.DateTimeFormat(getLocale(), { month }).format(new Date(2026, i, 1)));

export const monthsLong = () => monthNames("long");
