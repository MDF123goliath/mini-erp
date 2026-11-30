import { useState } from "react";

import { invoicesApi, salesApi } from "../../api/sales.js";
import ActionButton from "../../components/ActionButton.jsx";
import Alert from "../../components/Alert.jsx";
import Badge from "../../components/Badge.jsx";
import DataTable from "../../components/DataTable.jsx";
import FormButton from "../../components/FormButton.jsx";
import { formatDateTime, formatMoney } from "../../utils/format.js";
import { INVOICE_STATUS, SALE_STATUS } from "./badges.jsx";
import { paymentFormProps } from "./paymentForm.jsx";
import { t } from "../../i18n/index.js";

const lineColumns = [
  { key: "article", header: "Article", accessor: (l) => l.article_name, sub: (l) => l.article_sku },
  { key: "quantity", header: "Quantité", align: "end" },
  { key: "unit_price", header: "Prix unitaire", align: "end", format: formatMoney },
  { key: "line_total", header: "Total", align: "end", format: formatMoney },
];

/** Contenu de la fenêtre « Ouvrir » d'une vente : détail, facture, paiements et actions. */
export default function SaleDetail({ sale, canWrite, methods, close, onChanged }) {
  const [error, setError] = useState("");
  const invoice = sale.invoice;
  const canPay = canWrite && invoice?.status === "issued" && Number(invoice.balance) > 0;
  const done = () => {
    close();
    onChanged();
  };

  return (
    <>
      <p className="summary">
        <span>
          {t("Statut :")} <Badge map={SALE_STATUS} value={sale.status} />
        </span>
        <span>
          {t("Client :")} <strong>{t(sale.customer_name ?? "Client de passage")}</strong>
        </span>
        <span>
          {t("Vendeur :")} <strong>{sale.seller_name}</strong>
        </span>
        <span>{formatDateTime(sale.sale_date)}</span>
        {sale.sale_type === "reservation" && sale.reservation_expiry && (
          <span>
            {t("Réservée jusqu'au")} <strong>{formatDateTime(sale.reservation_expiry)}</strong>
          </span>
        )}
      </p>

      <DataTable columns={lineColumns} rows={sale.lines} />
      {Number(sale.discount_amount) > 0 && <p className="total">{t("Remise :")} − {formatMoney(sale.discount_amount)}</p>}
      <p className="total">{t("Total net :")} {formatMoney(sale.total_amount)}</p>

      {invoice && (
        <section className="panel" style={{ maxWidth: "none", marginTop: "1.5rem" }}>
          <h3 className="panel__title">
            {t("Facture {number}", { number: invoice.number })} <Badge map={INVOICE_STATUS} value={invoice.status} />
          </h3>
          <p className="summary">
            <span>
              {t("Total :")} <strong>{formatMoney(invoice.total_amount)}</strong>
            </span>
            <span>
              {t("Payé :")} <strong>{formatMoney(invoice.amount_paid)}</strong>
            </span>
            <span>
              {t("Reste :")} <strong>{formatMoney(invoice.balance)}</strong>
            </span>
          </p>
          {invoice.payments.length > 0 && (
            <ul className="plain-list">
              {invoice.payments.map((p) => (
                <li key={p.id}>
                  {formatDateTime(p.paid_at)} · {p.payment_method_name} · {formatMoney(p.amount)}
                  {p.transaction_ref && ` · ${p.transaction_ref}`}
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      <Alert messages={error} />
      <div className="form-actions">
        {invoice && (
          <ActionButton variant="default" onAction={() => invoicesApi.downloadPdf(invoice)} onError={(m) => setError(m)}>
            Télécharger la facture (PDF)
          </ActionButton>
        )}
        {canPay && <FormButton label="Enregistrer un paiement" {...paymentFormProps(invoice, methods)} onSaved={done} />}
        {canWrite && sale.status === "pending" && sale.sale_type === "reservation" && (
          <ActionButton
            variant="primary"
            confirm="Confirmer la réservation ? La facture sera émise."
            onAction={() => salesApi.confirm(sale.id)}
            onDone={done}
            onError={setError}
          >
            Confirmer la réservation
          </ActionButton>
        )}
        <span className="spacer" />
        {canWrite && ["pending", "confirmed"].includes(sale.status) && (
          <ActionButton
            variant="danger"
            confirm="Annuler cette vente ? Le stock sera remis en vente."
            onAction={() => salesApi.cancel(sale.id)}
            onDone={done}
            onError={setError}
          >
            Annuler la vente
          </ActionButton>
        )}
      </div>
    </>
  );
}

