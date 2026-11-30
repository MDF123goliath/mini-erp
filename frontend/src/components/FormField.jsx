import { tx } from "../i18n/index.js";

export default function FormField({ label, hint, children }) {
  return (
    <label className="field">
      <span>{tx(label)}</span>
      {children}
      {hint && <small className="field__hint">{tx(hint)}</small>}
    </label>
  );
}
