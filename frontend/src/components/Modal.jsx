import { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { t, tx } from "../i18n/index.js";

// Boîte de dialogue native (<dialog>) : focus piégé et Échap gérés par le navigateur.
// Rendue dans <body> pour ne pas hériter des styles du tableau ou de la page qui l'ouvre.
export default function Modal({ title, onClose, wide = false, children }) {
  const ref = useRef(null);

  useEffect(() => {
    const dialog = ref.current;
    if (dialog && !dialog.open) dialog.showModal();
    return () => {
      if (dialog?.open) dialog.close();
    };
  }, []);

  return createPortal(
    <dialog
      ref={ref}
      className={wide ? "modal modal--wide" : "modal"}
      aria-label={tx(title)}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onMouseDown={(event) => {
        if (event.target === ref.current) onClose();
      }}
    >
      <header className="modal__header">
        <h2 className="modal__title">{tx(title)}</h2>
        <button type="button" className="btn btn--small" onClick={onClose}>
          {t("Fermer")}
        </button>
      </header>
      <div className="modal__body">{children}</div>
    </dialog>,
    document.body,
  );
}
