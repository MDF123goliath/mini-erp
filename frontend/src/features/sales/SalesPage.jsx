import { articlesApi, OPTIONS_PARAMS } from "../../api/inventory.js";
import { customersApi, paymentMethodsApi, salesApi } from "../../api/sales.js";
import Badge from "../../components/Badge.jsx";
import CrudPage from "../../components/CrudPage.jsx";
import LinesField from "../../components/LinesField.jsx";
import { makeLine } from "../../components/makeLine.js";
import ModalButton from "../../components/ModalButton.jsx";
import { optionsFromMap, toOptions } from "../../components/options.js";
import { useItems } from "../../hooks/useList.js";
import { formatDateTime, formatMoney, toLocalInputValue } from "../../utils/format.js";
import { SALE_STATUS } from "./badges.jsx";
import { ACTIVE_METHODS } from "./paymentForm.jsx";
import SaleDetail from "./SaleDetail.jsx";
import { t } from "../../i18n/index.js";

const ACTIVE_ARTICLES = { ...OPTIONS_PARAMS, is_active: true };
const TYPE_OPTIONS = [
  { value: "purchase", label: "Achat" },
  { value: "reservation", label: "Réservation" },
];
const TYPE_LABEL = { purchase: "Achat", reservation: "Réservation" };

const columns = [
  { key: "reference", header: "Référence" },
  { key: "sale_date", header: "Date", format: formatDateTime, nowrap: true },
  { key: "customer_name", header: "Client", format: (name) => t(name ?? "Client de passage") },
  { key: "sale_type", header: "Type", format: (type) => t(TYPE_LABEL[type]) },
  { key: "total_amount", header: "Total", align: "end", format: formatMoney },
  { key: "status", header: "Statut", render: (s) => <Badge map={SALE_STATUS} value={s.status} /> },
  { key: "invoice", header: "Facture", accessor: (s) => s.invoice?.number },
];

function saleFields(articles, customers) {
  const byId = new Map(articles.map((a) => [a.id, a]));
  return [
    {
      name: "sale_type",
      label: "Type",
      type: "select",
      emptyLabel: false,
      defaultValue: "purchase",
      options: TYPE_OPTIONS,
      hint: (v) =>
        v.sale_type === "purchase"
          ? "Le stock sort tout de suite et la facture est émise."
          : "Le stock est mis de côté jusqu'à la confirmation ou la date limite.",
    },
    { name: "customer", label: "Client", type: "select", numeric: true, nullable: true, emptyLabel: "Client de passage", options: toOptions(customers) },
    {
      name: "reservation_expiry",
      label: "Date limite de la réservation",
      type: "datetime-local",
      required: true,
      full: true,
      showIf: (v) => v.sale_type === "reservation",
      defaultValue: toLocalInputValue(new Date(Date.now() + 24 * 3600 * 1000)),
      parse: (value) => new Date(value).toISOString(),
    },
    {
      name: "lines",
      type: "custom",
      emptyValue: [makeLine({ quantity: "1" })],
      parse: (lines) => lines.map((l) => ({ article: l.article === "" ? null : Number(l.article), quantity: Number(l.quantity) })),
      render: ({ value, onChange }) => (
        <LinesField
          value={value}
          onChange={onChange}
          ariaLabel="Articles vendus"
          addLabel="Ajouter un article"
          defaults={{ quantity: "1" }}
          columns={[
            {
              name: "article",
              label: "Article",
              type: "select",
              required: true,
              options: articles.map((a) => ({ value: a.id, label: t("{sku} · {name} (stock {stock})", { sku: a.sku, name: a.name, stock: a.current_stock }) })),
            },
            {
              name: "quantity",
              label: "Quantité",
              type: "number",
              min: 1,
              step: 1,
              required: true,
              width: "6rem",
              max: (line) => {
                const article = byId.get(Number(line.article));
                return article ? Math.max(article.current_stock, 1) : undefined;
              },
            },
            {
              name: "price",
              label: "Prix unitaire",
              type: "static",
              width: "8rem",
              render: (line) => (byId.get(Number(line.article)) ? formatMoney(byId.get(Number(line.article)).sale_price) : "—"),
            },
          ]}
        />
      ),
    },
    { name: "discount_amount", label: "Remise", type: "number", min: 0, step: "0.01", defaultValue: "0", parse: (v) => (v === "" ? "0" : v) },
  ];
}

const preview = (articles) => function previewTotal(values) {
  const price = new Map(articles.map((a) => [a.id, Number(a.sale_price)]));
  const subtotal = (values.lines ?? []).reduce((sum, l) => sum + (price.get(Number(l.article)) ?? 0) * (Number(l.quantity) || 0), 0);
  const discount = Number(values.discount_amount) || 0;
  return (
    <p className="total">
      {t("Total net :")} {formatMoney(Math.max(subtotal - discount, 0))}
      {discount > 0 && <span className="sub">{t("Articles :")} {formatMoney(subtotal)}</span>}
    </p>
  );
};

export default function SalesPage() {
  const articles = useItems(articlesApi.list, ACTIVE_ARTICLES);
  const customers = useItems(customersApi.list, OPTIONS_PARAMS);
  const methods = useItems(paymentMethodsApi.list, ACTIVE_METHODS);

  return (
    <CrudPage
      api={salesApi}
      module="sales"
      columns={columns}
      filters={[
        { name: "search", label: "Rechercher", placeholder: "Référence, client, facture" },
        { name: "sale_type", label: "Type", type: "select", options: [{ value: "purchase", label: "Achats" }, { value: "reservation", label: "Réservations" }] },
        { name: "status", label: "Statut", type: "select", options: optionsFromMap(SALE_STATUS) },
      ]}
      createForm={{
        label: "Nouvelle vente",
        wide: true,
        fields: saleFields(articles, customers),
        children: preview(articles),
        submitLabel: "Enregistrer la vente",
      }}
      rowActions={(sale, { reload, canWrite }) => (
        <ModalButton variant="link" label="Ouvrir" title={t("Vente {reference}", { reference: sale.reference })} wide>
          {(close) => <SaleDetail sale={sale} canWrite={canWrite} methods={methods} close={close} onChanged={reload} />}
        </ModalButton>
      )}
      empty="Aucune vente pour le moment. Enregistrez la première avec « Nouvelle vente »."
      emptyFiltered="Aucune vente ne correspond à ces filtres."
    />
  );
}
