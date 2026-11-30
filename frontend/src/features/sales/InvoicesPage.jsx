import { invoicesApi, paymentMethodsApi } from "../../api/sales.js";
import ActionButton from "../../components/ActionButton.jsx";
import Badge from "../../components/Badge.jsx";
import CrudPage from "../../components/CrudPage.jsx";
import FormButton from "../../components/FormButton.jsx";
import { optionsFromMap } from "../../components/options.js";
import { useItems } from "../../hooks/useList.js";
import { formatDate, formatMoney } from "../../utils/format.js";
import { INVOICE_STATUS } from "./badges.jsx";
import { ACTIVE_METHODS, paymentFormProps } from "./paymentForm.jsx";
import { t } from "../../i18n/index.js";

const columns = [
  { key: "number", header: "Numéro", sub: (i) => i.sale_reference },
  { key: "issue_date", header: "Date", format: formatDate },
  { key: "customer_name", header: "Client", format: (name) => t(name ?? "Client de passage") },
  { key: "total_amount", header: "Total", align: "end", format: formatMoney },
  { key: "amount_paid", header: "Payé", align: "end", format: formatMoney },
  { key: "balance", header: "Reste", align: "end", format: formatMoney },
  { key: "status", header: "Statut", render: (i) => <Badge map={INVOICE_STATUS} value={i.status} /> },
];

// Les factures naissent avec les ventes : cette page les consulte, les télécharge et les encaisse.
export default function InvoicesPage() {
  const methods = useItems(paymentMethodsApi.list, ACTIVE_METHODS);

  return (
    <CrudPage
      api={invoicesApi}
      module="sales"
      columns={columns}
      filters={[
        { name: "search", label: "Rechercher", placeholder: "Numéro, vente ou client" },
        { name: "status", label: "Statut", type: "select", options: optionsFromMap(INVOICE_STATUS) },
      ]}
      rowActions={(invoice, { reload, canWrite, setActionError }) => (
        <>
          <ActionButton onAction={() => invoicesApi.downloadPdf(invoice)} onError={setActionError}>
            PDF
          </ActionButton>
          {canWrite && invoice.status === "issued" && (
            <FormButton variant="link" label="Encaisser" {...paymentFormProps(invoice, methods)} onSaved={reload} />
          )}
        </>
      )}
      empty="Aucune facture pour le moment. Elles sont créées avec les ventes."
      emptyFiltered="Aucune facture ne correspond à ces filtres."
    />
  );
}
