// Traduction français / anglais, sans dépendance.
//
// Le français est la langue d'origine du code : on écrit t("Texte en français") et le
// dictionnaire anglais (en.js) associe chaque texte à sa traduction. Un texte absent du
// dictionnaire reste affiché tel quel (en français), il ne casse jamais l'écran.
//
//   t("Enregistrer")                                  -> "Save"
//   t("Bonjour {name}", { name: "Awa" })              -> "Hello Awa"
//   tx(nœud)                                          -> traduit si c'est un texte, sinon renvoie le nœud
//
// Le choix est gardé dans localStorage ; changer de langue vide le cache de l'API (le serveur
// répond selon l'en-tête Accept-Language) et remonte l'interface (voir LanguageContext.jsx).

import { responseCache } from "../api/cache.js";
import en from "./en.js";

export const LANGUAGES = ["fr", "en"];
const LOCALES = { fr: "fr-FR", en: "en-GB" };
const STORAGE_KEY = "miniErp.lang";

function readStored() {
  try {
    const value = localStorage.getItem(STORAGE_KEY);
    return LANGUAGES.includes(value) ? value : "fr";
  } catch {
    return "fr";
  }
}

let current = readStored();
const listeners = new Set();

export const getLanguage = () => current;
/** Code de langue pour Intl / toLocaleString : fr-FR ou en-GB. */
export const getLocale = () => LOCALES[current];

export function subscribe(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function setLanguage(language) {
  if (!LANGUAGES.includes(language) || language === current) return;
  current = language;
  try {
    localStorage.setItem(STORAGE_KEY, language);
  } catch {
    // stockage indisponible : le choix vaut pour cette visite seulement
  }
  if (typeof document !== "undefined") document.documentElement.lang = language;
  responseCache.clear();
  listeners.forEach((listener) => listener());
}

export function t(text, params) {
  if (typeof text !== "string") return text;
  const translated = current === "en" ? (en[text] ?? text) : text;
  return params
    ? translated.replace(/\{(\w+)\}/g, (match, key) => (key in params ? params[key] : match))
    : translated;
}

/** Traduit un libellé s'il s'agit d'un texte ; laisse passer tout autre contenu React. */
export const tx = (node) => (typeof node === "string" ? t(node) : node);

if (typeof document !== "undefined") document.documentElement.lang = current;
