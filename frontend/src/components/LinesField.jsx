import Button from "./Button.jsx";
import { t, tx } from "../i18n/index.js";
import { makeLine } from "./makeLine.js";

/**
 * Éditeur de lignes (article, quantité, prix...) pour un champ « custom » du Form.
 *
 * columns : [{ name, label, type: "select"|"number"|"static", options, min, step, required,
 *              placeholder (texte ou fonction(ligne)), render(ligne) pour "static", width }]
 * La première colonne prend la place restante ; les autres ont une largeur fixe (width).
 */
export default function LinesField({
  value,
  onChange,
  columns,
  disabled = false,
  addLabel = "Ajouter une ligne",
  defaults = {},
  ariaLabel = "Lignes",
}) {
  const lines = value ?? [];
  const template = columns
    .map((column, index) => (index === 0 ? "minmax(0, 1fr)" : (column.width ?? "7.5rem")))
    .concat(disabled ? [] : ["auto"])
    .join(" ");

  const update = (key, name, newValue) =>
    onChange(lines.map((line) => (line.key === key ? { ...line, [name]: newValue } : line)));

  return (
    <>
      <div className="lines" role="group" aria-label={t(ariaLabel)}>
        {lines.map((line) => (
          <div className="lines__row" key={line.key} style={{ "--cols": template }}>
            {columns.map((column) => (
              <div className="field" key={column.name}>
                <span>{tx(column.label)}</span>
                {column.type === "static" ? (
                  <input value={column.render(line)} readOnly tabIndex={-1} />
                ) : column.type === "select" ? (
                  <select
                    value={line[column.name] ?? ""}
                    onChange={(e) => update(line.key, column.name, e.target.value)}
                    required={column.required}
                    disabled={disabled}
                    aria-label={tx(column.label)}
                  >
                    <option value="">{t("Choisir…")}</option>
                    {(column.options ?? []).map((option) => (
                      <option key={option.value} value={option.value}>
                        {tx(option.label)}
                      </option>
                    ))}
                  </select>
                ) : (
                  <input
                    type="number"
                    value={line[column.name] ?? ""}
                    min={column.min}
                    max={typeof column.max === "function" ? column.max(line) : column.max}
                    step={column.step}
                    required={column.required}
                    disabled={disabled}
                    aria-label={tx(column.label)}
                    placeholder={tx(typeof column.placeholder === "function" ? column.placeholder(line) : column.placeholder)}
                    onChange={(e) => update(line.key, column.name, e.target.value)}
                  />
                )}
              </div>
            ))}
            {!disabled && (
              <Button
                size="small"
                disabled={lines.length === 1}
                onClick={() => onChange(lines.filter((l) => l.key !== line.key))}
              >
                {t("Retirer")}
              </Button>
            )}
          </div>
        ))}
      </div>
      {!disabled && (
        <Button size="small" onClick={() => onChange([...lines, makeLine(defaults)])}>
          {tx(addLabel)}
        </Button>
      )}
    </>
  );
}
