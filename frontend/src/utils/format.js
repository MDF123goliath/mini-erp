import { getLocale } from "../i18n/index.js";

// Les formats suivent la langue choisie : 1 234,50 / 23/11/2026 en français, 1,234.50 / 23/11/2026 en anglais.
const money = () =>
  new Intl.NumberFormat(getLocale(), { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const formatMoney = (value) =>
  value === null || value === undefined || value === "" ? "—" : money().format(Number(value))+" XAF";

// Date seule (AAAA-MM-JJ) : on évite le décalage de fuseau horaire.
export const formatDate = (iso) =>
  iso ? new Date(`${iso}T00:00:00`).toLocaleDateString(getLocale()) : "—";

export const formatDateTime = (iso) =>
  iso ? new Date(iso).toLocaleString(getLocale(), { dateStyle: "short", timeStyle: "short" }) : "—";

export const todayISO = () => new Date().toISOString().slice(0, 10);

// Valeur pour <input type="datetime-local"> (heure locale, sans fuseau).
export const toLocalInputValue = (date) => {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
};

// "08:30:00" -> "08:30"
export const formatTime = (value) => (value ? value.slice(0, 5) : "—");

export const formatPercent = (value) =>
  value === null || value === undefined
    ? "—"
    : `${Number(value).toLocaleString(getLocale(), { maximumFractionDigits: 1 })} %`;
