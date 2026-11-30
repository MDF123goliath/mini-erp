import { paymentsApi } from "../../api/sales.js";
import { toOptions } from "../../components/options.js";
import { formatMoney } from "../../utils/format.js";
import { t } from "../../i18n/index.js";

export const ACTIVE_METHODS = { page_size: 200, ordering: "name", is_active: true };

/**
 * Propriétés d'un <FormButton> d'encaissement pour une facture :
 *   <FormButton label="Encaisser" {...paymentFormProps(invoice, methods)} onSaved={reload} />
 * invoice : { id, number, balance } ; methods : moyens de paiement actifs.
 */
export function paymentFormProps(invoice, methods) {
  return {
    title: t("Paiement de la facture {number}", { number: invoice.number }),
    submitLabel: "Enregistrer le paiement",
    fields: [
      { name: "payment_method", label: "Moyen de paiement", type: "select", numeric: true, required: true, options: toOptions(methods) },
      {
        name: "amount",
        label: "Montant reçu",
        type: "number",
        min: "0.01",
        step: "0.01",
        max: invoice.balance,
        required: true,
        defaultValue: String(invoice.balance),
        hint: "Un paiement partiel est possible.",
      },
      { name: "transaction_ref", label: "Référence du paiement", maxLength: 100, placeholder: "N° de reçu, de transaction…" },
    ],
    intro: (
      <p className="summary">
        <span>
          {t("Reste à payer :")} <strong>{formatMoney(invoice.balance)}</strong>
        </span>
      </p>
    ),
    onSubmit: (values) => paymentsApi.create({ invoice: invoice.id, ...values }),
  };
}
