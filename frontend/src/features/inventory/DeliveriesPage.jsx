import { articlesApi, deliveriesApi, OPTIONS_PARAMS, suppliersApi } from "../../api/inventory.js";
import ActionButton from "../../components/ActionButton.jsx";
import Badge from "../../components/Badge.jsx";
import CrudPage from "../../components/CrudPage.jsx";
import FormButton from "../../components/FormButton.jsx";
import LinesField from "../../components/LinesField.jsx";
import { makeLine } from "../../components/makeLine.js";
import { optionsFromMap, toOptions } from "../../components/options.js";
import { useItems } from "../../hooks/useList.js";
import { formatDate, formatMoney, todayISO } from "../../utils/format.js";
import { t } from "../../i18n/index.js";

const STATUS = {
  pending: ["En attente", "badge badge--warn"],
  received: ["Reçue", "badge badge--ok"],
  cancelled: ["Annulée", "badge badge--muted"],
};

const ACTIVE = { ...OPTIONS_PARAMS, is_active: true };

const columns = [
  { key: "reference", header: "Référence" },
  { key: "supplier_name", header: "Fournisseur" },
  { key: "delivery_date", header: "Date", format: formatDate },
  { key: "lines", header: "Articles", align: "end", accessor: (d) => d.lines.length },
  { key: "total_cost", header: "Total", align: "end", format: formatMoney },
  { key: "status", header: "Statut", render: (d) => <Badge map={STATUS} value={d.status} /> },
];

// Les champs dépendent des listes chargées (fournisseurs, articles) et de la livraison ouverte :
// on garde le fournisseur et les articles d'une livraison existante même s'ils sont désactivés depuis.
function deliveryFields({ suppliers, articles, delivery }) {
  const known = new Set(articles.map((a) => a.id));
  const articleOptions = [
    ...articles.map((a) => ({ value: a.id, label: `${a.sku} · ${a.name}` })),
    ...(delivery?.lines ?? [])
      .filter((l) => !known.has(l.article))
      .map((l) => ({ value: l.article, label: `${l.article_sku} · ${l.article_name}` })),
  ];
  const supplierOptions = toOptions(suppliers);
  if (delivery && !suppliers.some((s) => s.id === delivery.supplier)) {
    supplierOptions.push({ value: delivery.supplier, label: delivery.supplier_name });
  }
  const purchasePrice = new Map(articles.map((a) => [a.id, a.purchase_price]));

  return [
    { name: "supplier", label: "Fournisseur", type: "select", numeric: true, required: true, options: supplierOptions },
    { name: "delivery_date", label: "Date de livraison", type: "date", required: true, defaultValue: todayISO() },
    { name: "note", label: "Note", full: true },
    {
      name: "lines",
      type: "custom",
      emptyValue: [makeLine({ quantity: "1" })],
      parse: (lines) =>
        lines.map((l) => ({
          article: l.article === "" ? null : Number(l.article),
          quantity: Number(l.quantity),
          ...(l.unit_cost !== "" && l.unit_cost != null ? { unit_cost: l.unit_cost } : {}),
        })),
      render: ({ value, onChange, disabled }) => (
        <LinesField
          value={value}
          onChange={onChange}
          disabled={disabled}
          ariaLabel="Articles livrés"
          addLabel="Ajouter un article"
          defaults={{ quantity: "1" }}
          columns={[
            { name: "article", label: "Article", type: "select", options: articleOptions, required: true },
            { name: "quantity", label: "Quantité", type: "number", min: 1, step: 1, required: true, width: "6rem" },
            {
              name: "unit_cost",
              label: "Coût unitaire",
              type: "number",
              min: 0,
              step: "0.01",
              width: "8rem",
              placeholder: (line) => String(purchasePrice.get(Number(line.article)) ?? "Prix d'achat"),
            },
          ]}
        />
      ),
    },
  ];
}

// Total estimé : coût saisi, sinon prix d'achat de l'article.
const estimatedTotal = (values, articles) => {
  const price = new Map(articles.map((a) => [a.id, Number(a.purchase_price)]));
  return (values.lines ?? []).reduce((sum, l) => {
    const cost = l.unit_cost !== "" && l.unit_cost != null ? Number(l.unit_cost) : (price.get(Number(l.article)) ?? 0);
    return sum + (Number(l.quantity) || 0) * cost;
  }, 0);
};

function DeliveryButton({ delivery, suppliers, articles, canWrite, reload }) {
  const editable = canWrite && delivery.status === "pending";

  return (
    <FormButton
      variant="link"
      label={editable ? "Ouvrir" : "Détails"}
      title={t("Livraison {reference}", { reference: delivery.reference })}
      wide
      readOnly={!editable}
      fields={deliveryFields({ suppliers, articles, delivery })}
      initialValues={{
        ...delivery,
        lines: delivery.lines.map((l) => makeLine({ article: l.article, quantity: String(l.quantity), unit_cost: l.unit_cost })),
      }}
      intro={
        <p className="summary">
          <span>
            {t("Statut :")} <Badge map={STATUS} value={delivery.status} />
          </span>
          {delivery.received_by_name && (
            <span>
              {t("Reçue par")} <strong>{delivery.received_by_name}</strong>
            </span>
          )}
        </p>
      }
      onSubmit={(values) => deliveriesApi.update(delivery.id, values)}
      onSaved={reload}
      footer={
        editable
          ? ({ close, setErrors }) => {
              const done = () => {
                close();
                reload();
              };
              const fail = (message) => setErrors(message ? [message] : []);
              return (
                <>
                  <ActionButton
                    variant="default"
                    confirm="Réceptionner cette livraison ? Le stock sera mis à jour."
                    onAction={() => deliveriesApi.receive(delivery.id)}
                    onDone={done}
                    onError={fail}
                  >
                    Réceptionner
                  </ActionButton>
                  <span className="spacer" />
                  <ActionButton
                    variant="danger"
                    confirm="Annuler cette livraison ? Cette action est définitive."
                    onAction={() => deliveriesApi.cancel(delivery.id)}
                    onDone={done}
                    onError={fail}
                  >
                    Annuler la livraison
                  </ActionButton>
                </>
              );
            }
          : undefined
      }
    >
      {(values) => <p className="total">{t("Total :")} {formatMoney(editable ? estimatedTotal(values, articles) : delivery.total_cost)}</p>}
    </FormButton>
  );
}

export default function DeliveriesPage() {
  const suppliers = useItems(suppliersApi.list, ACTIVE);
  const articles = useItems(articlesApi.list, ACTIVE);

  return (
    <CrudPage
      api={deliveriesApi}
      module="inventory"
      columns={columns}
      filters={[
        { name: "search", label: "Rechercher", placeholder: "Référence ou fournisseur" },
        { name: "status", label: "Statut", type: "select", options: optionsFromMap(STATUS) },
      ]}
      createForm={{
        label: "Nouvelle livraison",
        wide: true,
        fields: deliveryFields({ suppliers, articles }),
        submitLabel: "Créer la livraison",
        children: (values) => <p className="total">{t("Total :")} {formatMoney(estimatedTotal(values, articles))}</p>,
      }}
      rowActions={(delivery, { reload, canWrite }) => (
        <DeliveryButton delivery={delivery} suppliers={suppliers} articles={articles} canWrite={canWrite} reload={reload} />
      )}
      empty="Aucune livraison pour le moment."
      emptyFiltered="Aucune livraison ne correspond à ces filtres."
    />
  );
}
