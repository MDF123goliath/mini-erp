import { useCallback, useState } from "react";

import Button from "./Button.jsx";
import Modal from "./Modal.jsx";

/**
 * Un bouton qui ouvre une fenêtre. Le contenu est monté à l'ouverture (état neuf à chaque fois)
 * et reçoit la fonction close : <ModalButton label="Détails">{(close) => <Panneau />}</ModalButton>
 */
export default function ModalButton({
  label,
  title,
  wide = false,
  variant = "default",
  size,
  disabled,
  className,
  children,
}) {
  const [open, setOpen] = useState(false);
  const close = useCallback(() => setOpen(false), []);

  return (
    <>
      <Button variant={variant} size={size} disabled={disabled} className={className} onClick={() => setOpen(true)}>
        {label}
      </Button>
      {open && (
        <Modal title={title ?? (typeof label === "string" ? label : "")} wide={wide} onClose={close}>
          {typeof children === "function" ? children(close) : children}
        </Modal>
      )}
    </>
  );
}
