import { t, tx } from "../i18n/index.js";

/** Sélecteur de vue (onglets compacts) : options = [{ value, label }]. */
export default function SegmentedControl({ options, value, onChange, label = "Vue" }) {
  return (
    <div className="segmented" role="group" aria-label={t(label)}>
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={value === option.value}
          onClick={() => onChange(option.value)}
        >
          {tx(option.label)}
        </button>
      ))}
    </div>
  );
}
