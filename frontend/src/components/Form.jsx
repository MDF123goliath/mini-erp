import { useState } from "react";

import { apiErrors } from "../api/errors.js";
import Alert from "./Alert.jsx";
import Button from "./Button.jsx";
import FormField from "./FormField.jsx";
import { t, tx } from "../i18n/index.js";

const FULL_WIDTH = ["textarea", "custom", "checkbox"];

function initialValue(field, initialValues) {
  const given = initialValues[field.name];
  if (given !== undefined && given !== null) return given;
  if ("defaultValue" in field) return field.defaultValue;
  if (field.type === "checkbox") return false;
  if (field.type === "custom") return field.emptyValue ?? null;
  return "";
}

// Convertit la valeur saisie en valeur envoyée à l'API.
function parseValue(field, value, values) {
  if (field.parse) return field.parse(value, values);
  if (field.type === "checkbox") return Boolean(value);
  if (field.type === "custom") return value;
  if (value === "" || value === null || value === undefined) return field.nullable ? null : "";
  return field.numeric ? Number(value) : value;
}

// Un libellé ou une aide peut dépendre des valeurs saisies : texte ou fonction(values).
const resolve = (property, values) => tx(typeof property === "function" ? property(values) : property);

function Control({ field, value, setValue, values, disabled, autoFocus }) {
  const type = field.type ?? "text";
  const off = typeof field.disabled === "function" ? field.disabled(values) : field.disabled;
  const common = {
    value,
    required: field.required,
    disabled: disabled || off,
    autoFocus,
  };

  if (type === "custom") {
    return field.render({ value, onChange: setValue, values, disabled: common.disabled });
  }
  if (type === "textarea") {
    return (
      <textarea
        {...common}
        rows={field.rows ?? 2}
        maxLength={field.maxLength}
        placeholder={tx(field.placeholder)}
        onChange={(e) => setValue(e.target.value)}
      />
    );
  }
  if (type === "select") {
    const emptyLabel = tx(field.emptyLabel ?? (field.required ? "Choisir…" : "Aucun"));
    return (
      <select {...common} onChange={(e) => setValue(e.target.value)}>
        {emptyLabel !== false && <option value="">{emptyLabel}</option>}
        {(field.options ?? []).map((option) => (
          <option key={option.value} value={option.value}>
            {tx(option.label)}
          </option>
        ))}
      </select>
    );
  }
  return (
    <input
      {...common}
      type={type}
      min={resolve(field.min, values)}
      max={resolve(field.max, values)}
      step={field.step}
      maxLength={field.maxLength}
      placeholder={tx(field.placeholder)}
      autoComplete={field.autoComplete}
      onChange={(e) => setValue(e.target.value)}
    />
  );
}

/**
 * Formulaire piloté par une description des champs.
 *
 * fields : [{ name, label, type, required, options, hint, showIf(values), ... }]
 *   types : text, email, password, number, date, time, datetime-local, textarea, select, checkbox, custom
 *   numeric: true  -> envoie un nombre ; nullable: true -> "" devient null ; parse(valeur, valeurs) pour le reste
 *   custom : render({ value, onChange, values, disabled }) pour un éditeur spécifique (lignes, matrice...)
 * onSubmit(payload, valeursSaisies) : async ; une erreur de l'API s'affiche dans le formulaire.
 * label / hint / min / max d'un champ, submitVariant : valeur ou fonction(values) pour s'adapter à la saisie.
 * intro / children / footer : contenu libre (fonction de values) avant les champs / avant les boutons / après.
 */
export default function Form({
  fields,
  initialValues = {},
  onSubmit,
  onCancel,
  submitLabel = "Enregistrer",
  savingLabel = "Enregistrement…",
  submitVariant = "primary",
  cancelLabel = "Annuler",
  readOnly = false,
  canSubmit,
  confirmBeforeSubmit,
  intro,
  children,
  footer,
}) {
  const [values, setValues] = useState(() =>
    Object.fromEntries(fields.map((field) => [field.name, initialValue(field, initialValues)])),
  );
  const [errors, setErrors] = useState([]);
  const [saving, setSaving] = useState(false);

  const setValue = (name) => (value) => setValues((current) => ({ ...current, [name]: value }));
  const visible = fields.filter((field) => !field.showIf || field.showIf(values));
  const firstFocusable = visible.find(
    (field) => !["checkbox", "custom", "select"].includes(field.type ?? "text") && !field.disabled,
  );

  async function handleSubmit(event) {
    event.preventDefault();
    if (readOnly) return;
    const payload = {};
    for (const field of visible) {
      if (!field.omit) payload[field.name] = parseValue(field, values[field.name], values);
    }
    const question = confirmBeforeSubmit?.(values, payload);
    if (question && !window.confirm(t(question))) return;

    setErrors([]);
    setSaving(true);
    try {
      await onSubmit(payload, values);
    } catch (error) {
      setErrors(apiErrors(error));
    }
    setSaving(false);
  }

  function renderField(field) {
    const type = field.type ?? "text";
    const full = field.full ?? FULL_WIDTH.includes(type);
    const control = (
      <Control
        field={field}
        value={values[field.name]}
        setValue={setValue(field.name)}
        values={values}
        disabled={readOnly}
        autoFocus={field === firstFocusable}
      />
    );

    if (type === "checkbox") {
      return (
        <label key={field.name} className={full ? "check full" : "check"}>
          <input
            type="checkbox"
            checked={Boolean(values[field.name])}
            disabled={readOnly || field.disabled}
            onChange={(e) => setValue(field.name)(e.target.checked)}
          />
          {resolve(field.label, values)}
        </label>
      );
    }
    if (type === "custom") {
      return (
        <div key={field.name} className="full">
          {field.label && <p className="form-label">{resolve(field.label, values)}</p>}
          {control}
        </div>
      );
    }
    return (
      <div key={field.name} className={full ? "full" : undefined}>
        <FormField label={resolve(field.label, values)} hint={resolve(field.hint, values)}>
          {control}
        </FormField>
      </div>
    );
  }

  return (
    <form onSubmit={handleSubmit}>
      {typeof intro === "function" ? intro(values) : intro}
      <div className="form-grid">{visible.map(renderField)}</div>
      {typeof children === "function" ? children(values) : children}
      <Alert messages={errors} />
      <div className="form-actions">
        {!readOnly && (
          <Button
            type="submit"
            variant={resolve(submitVariant, values)}
            loading={saving}
            loadingLabel={savingLabel}
            disabled={canSubmit ? !canSubmit(values) : false}
          >
            {submitLabel}
          </Button>
        )}
        {onCancel && <Button onClick={onCancel}>{readOnly ? "Fermer" : cancelLabel}</Button>}
        {footer?.({ values, saving, setErrors, close: onCancel })}
      </div>
    </form>
  );
}
