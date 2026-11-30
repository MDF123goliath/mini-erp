import { useLanguage } from "../i18n/LanguageContext.jsx";

function FranceFlag() {
  return (
    <svg viewBox="0 0 3 2" aria-hidden="true" focusable="false">
      <rect width="1" height="2" fill="#0055A4" />
      <rect x="1" width="1" height="2" fill="#FFFFFF" />
      <rect x="2" width="1" height="2" fill="#EF4135" />
    </svg>
  );
}

function UnitedKingdomFlag() {
  return (
    <svg viewBox="0 0 60 30" aria-hidden="true" focusable="false">
      <clipPath id="flag-uk-frame">
        <path d="M0,0 v30 h60 v-30 z" />
      </clipPath>
      <clipPath id="flag-uk-corners">
        <path d="M30,15 h30 v15 z v15 h-30 z h-30 v-15 z v-15 h30 z" />
      </clipPath>
      <g clipPath="url(#flag-uk-frame)">
        <path d="M0,0 v30 h60 v-30 z" fill="#012169" />
        <path d="M0,0 L60,30 M60,0 L0,30" stroke="#FFFFFF" strokeWidth="6" />
        <path d="M0,0 L60,30 M60,0 L0,30" clipPath="url(#flag-uk-corners)" stroke="#C8102E" strokeWidth="4" />
        <path d="M30,0 v30 M0,15 h60" stroke="#FFFFFF" strokeWidth="10" />
        <path d="M30,0 v30 M0,15 h60" stroke="#C8102E" strokeWidth="6" />
      </g>
    </svg>
  );
}

/** Bouton-icône : affiche le drapeau de la langue active ; un clic passe à l'autre langue. */
export default function LanguageSwitch({ className = "" }) {
  const { language, toggleLanguage } = useLanguage();
  const french = language === "fr";
  const label = french
    ? "Langue : français (cliquer pour passer en anglais)"
    : "Language: English (click to switch to French)";

  return (
    <button
      type="button"
      className={`lang-switch${className ? ` ${className}` : ""}`}
      onClick={toggleLanguage}
      aria-label={label}
      title={label}
      data-language={language}
    >
      {french ? <FranceFlag /> : <UnitedKingdomFlag />}
    </button>
  );
}
