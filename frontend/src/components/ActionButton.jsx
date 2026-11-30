import { useState } from "react";

import { apiError } from "../api/errors.js";
import Button from "./Button.jsx";
import { t } from "../i18n/index.js";

/**
 * Bouton qui exécute une action asynchrone (supprimer, approuver, réceptionner...),
 * avec confirmation facultative. onDone(résultat) en cas de succès ;
 * onError(message) en cas d'échec (sinon une alerte du navigateur est affichée).
 */
export default function ActionButton({
  onAction,
  onDone,
  onError,
  confirm,
  variant = "link",
  size,
  disabled,
  children,
  ...rest
}) {
  const [busy, setBusy] = useState(false);

  async function handleClick() {
    if (confirm && !window.confirm(t(confirm))) return;
    setBusy(true);
    onError?.("");
    try {
      const result = await onAction();
      onDone?.(result);
    } catch (error) {
      const message = apiError(error);
      if (onError) onError(message);
      else window.alert(t(message));
    }
    setBusy(false);
  }

  return (
    <Button variant={variant} size={size} disabled={disabled} loading={busy} onClick={handleClick} {...rest}>
      {children}
    </Button>
  );
}
