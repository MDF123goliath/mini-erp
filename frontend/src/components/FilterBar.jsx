import FormField from "./FormField.jsx";
import { tx } from "../i18n/index.js";

/**
 * Barre de filtres au-dessus d'un tableau.
 * filters : [{ name, label, type: "search"|"select"|"date"|"number"|"checkbox", options, emptyLabel, placeholder }]
 * values / onChange(name, value) : état des filtres (voir useResourceList).
 * children : boutons alignés à droite (ex. « Nouvel article »).
 */
export default function FilterBar({ filters = [], values, onChange, children }) {
  return (
    <div className="toolbar">
      {filters.map((filter) => {
        const type = filter.type ?? "search";
        const value = values[filter.name] ?? (type === "checkbox" ? false : "");

        if (type === "checkbox") {
          return (
            <label key={filter.name} className="check">
              <input type="checkbox" checked={Boolean(value)} onChange={(e) => onChange(filter.name, e.target.checked)} />
              {tx(filter.label)}
            </label>
          );
        }
        return (
          <FormField key={filter.name} label={filter.label}>
            {type === "select" ? (
              <select value={value} onChange={(e) => onChange(filter.name, e.target.value)}>
                <option value="">{tx(filter.emptyLabel ?? "Tous")}</option>
                {(filter.options ?? []).map((option) => (
                  <option key={option.value} value={option.value}>
                    {tx(option.label)}
                  </option>
                ))}
              </select>
            ) : (
              <input
                type={type}
                value={value}
                min={filter.min}
                max={filter.max}
                placeholder={tx(filter.placeholder)}
                onChange={(e) => onChange(filter.name, e.target.value)}
              />
            )}
          </FormField>
        );
      })}
      <span className="toolbar__spacer" />
      {children}
    </div>
  );
}
