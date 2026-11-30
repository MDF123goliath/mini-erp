import Form from "./Form.jsx";
import ModalButton from "./ModalButton.jsx";

/**
 * Un bouton qui, au clic, ouvre un formulaire. À l'enregistrement, la fenêtre se ferme puis
 * onSaved(résultat) est appelé (typiquement : recharger la liste).
 *
 *   <FormButton label="Nouvel article" fields={fields} onSubmit={api.create} onSaved={reload} />
 *   <FormButton variant="link" label="Modifier" title="Modifier X" fields={fields}
 *               initialValues={row} onSubmit={(v) => api.update(row.id, v)} onSaved={reload} />
 *
 * Les autres props (submitLabel, readOnly, children, footer, confirmBeforeSubmit...) vont au Form.
 */
export default function FormButton({
  label,
  title,
  wide,
  variant = "primary",
  size,
  disabled,
  onSubmit,
  onSaved,
  ...formProps
}) {
  return (
    <ModalButton label={label} title={title} wide={wide} variant={variant} size={size} disabled={disabled}>
      {(close) => (
        <Form
          {...formProps}
          onCancel={close}
          onSubmit={async (payload, values) => {
            const result = await onSubmit(payload, values);
            close();
            onSaved?.(result);
          }}
        />
      )}
    </ModalButton>
  );
}
