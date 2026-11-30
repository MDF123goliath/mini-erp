import { createContext, Fragment, useContext, useEffect, useMemo, useState } from "react";

import { getLanguage, setLanguage, subscribe } from "./index.js";

const toggle = () => setLanguage(getLanguage() === "fr" ? "en" : "fr");

const LanguageContext = createContext({
  language: getLanguage(),
  setLanguage,
  toggleLanguage: toggle,
});

export function LanguageProvider({ children }) {
  const [language, setCurrent] = useState(getLanguage);
  useEffect(() => subscribe(() => setCurrent(getLanguage())), []);
  const value = useMemo(() => ({ language, setLanguage, toggleLanguage: toggle }), [language]);
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

/**
 * Remonte l'interface à chaque changement de langue : tous les textes sont ainsi recalculés,
 * y compris ceux qui appellent t() sans passer par un hook. La session et l'adresse sont conservées.
 */
export function LanguageBoundary({ children }) {
  const { language } = useLanguage();
  return <Fragment key={language}>{children}</Fragment>;
}

// eslint-disable-next-line react-refresh/only-export-components
export const useLanguage = () => useContext(LanguageContext);
