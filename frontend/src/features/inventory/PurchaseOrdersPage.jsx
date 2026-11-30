import { useState } from "react";

import {
  articlesApi,
  OPTIONS_PARAMS,
  purchaseOrdersApi,
  suppliersApi,
} from "../../api/inventory.js";
import ActionButton from "../../components/ActionButton.jsx";
import Alert from "../../components/Alert.jsx";
import Badge from "../../components/Badge.jsx";
import CrudPage from "../../components/CrudPage.jsx";
import DataTable from "../../components/DataTable.jsx";
import FormButton from "../../components/FormButton.jsx";
import LinesField from "../../components/LinesField.jsx";
import { makeLine } from "../../components/makeLine.js";
import ModalButton from "../../components/ModalButton.jsx";
import { optionsFromMap, toOptions } from "../../components/options.js";
import { useItems } from "../../hooks/useList.js";
import { t } from "../../i18n/index.js";
import { formatDate, formatMoney, todayISO } from "../../utils/format.js";

const PO_STATUS = {
  ordered: ["Commandée", "badge"],
  partial: ["Reçue partiellement", "badge badge--warn"],
  received: ["Reçue", "badge badge--ok"],
  closed: ["Clôturée", "badge badge--muted"],
  cancelled: ["Annulée", "badge badge--muted"],
};

const ACTIVE = { ...OPTIONS_PARAMS, is_active: true };

const columns = [
  { key: "reference", header: "Référence" },
  { key: "supplier_name", header: "Fournisseur" },
  { key: "order_date", header: "Date", format: formatDate },
  { key: "expected_date", header: "Livraison prévue", format: formatDate },
  { key: "total_cost", header: "Total", align: "end", format: formatMoney },
  { key: "status", header: "Statut", render: (po) => <Badge map={PO_STATUS} value={po.status} /> },
];

const lineColumns = [
  { key: "article", header: "Article", accessor: (l) => l.article_name, sub: (l) => l.article_sku },
  { key: "quantity", header: "Commandé", align: "end" },
  { key: "received_quantity", header: "Reçu", align: "end" },
  { key: "remaining_quantity", header: "Reste", align: "end" },
  { key: "unit_cost", header: "Coût unitaire", align: "end", format: formatMoney },
  { key: "line_total", header: "Total", align: "end", format: formatMoney },
];

function poFields({ suppliers, articles, po }) {
  const known = new Set(articles.map((a) => a.id));
  const articleOptions = [
    ...articles.map((a) => ({ value: a.id, label: `${a.sku} · ${a.name}` })),
    ...(po?.lines ?? [])
      .filter((l) => !known.has(l.article))
      .map((l) => ({ value: l.article, label: `${l.article_sku} · ${l.article_name}` })),
  ];
  const supplierOptions = toOptions(suppliers);
  if (po && !suppliers.some((s) => s.id === po.supplier)) {
    supplierOptions.push({ value: po.supplier, label: po.supplier_name });
  }
  const purchasePrice = new Map(articles.map((a) => [a.id, a.purchase_price]));

  return [
    { name: "supplier", label: "Fournisseur", type: "select", numeric: true, required: true, options: supplierOptions },
    { name: "order_date", label: "Date de commande", type: "date", required: true, defaultValue: todayISO() },
    { name: "expected_date", label: "Date prévue", type: "date", nullable: true, min: (v) => v.order_date, hint: "Calculée depuis le délai fournisseur si vide." },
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
          ariaLabel="Articles commandés"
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
              placeholder: (line) => String(purchasePrice.get(Number(line.article)) ?? "Tarif fournisseur"),
            },
          ]}
        />
      ),
    },
  ];
}

function receiveFormProps(po) {
  const remaining = po.lines.filter((l) => l.remaining_quantity > 0);
  const byArticle = new Map(remaining.map((l) => [l.article, l]));
  const options = remaining.map((l) => ({
    value: l.article,
    label: t("{sku} · {name} (reste {qty})", { sku: l.article_sku, name: l.article_name, qty: l.remaining_quantity }),
  }));

  return {
    title: t("Réceptionner {reference}", { reference: po.reference }),
    wide: true,
    submitLabel: "Valider la réception",
    initialValues: {
      delivery_date: todayISO(),
      lines: remaining.map((l) => makeLine({ article: String(l.article), quantity: String(l.remaining_quantity) })),
    },
    fields: [
      { name: "delivery_date", label: "Date de livraison", type: "date", required: true },
      { name: "note", label: "Note" },
      {
        name: "lines",
        type: "custom",
        parse: (lines) =>
          lines
            .filter((l) => Number(l.quantity) > 0)
            .map((l) => ({ article: Number(l.article), quantity: Number(l.quantity) })),
        render: ({ value, onChange }) => (
          <LinesField
            value={value}
            onChange={onChange}
            ariaLabel="Quantités reçues"
            addLabel="Ajouter une ligne"
            columns={[
              { name: "article", label: "Article", type: "select", options, required: true },
              {
                name: "quantity",
                label: "Quantité reçue",
                type: "number",
                min: 1,
                step: 1,
                required: true,
                width: "8rem",
                max: (line) => byArticle.get(Number(line.article))?.remaining_quantity,
              },
            ]}
          />
        ),
      },
    ],
    onSubmit: (values) => purchaseOrdersApi.receive(po.id, values),
  };
}

function PurchaseOrderDetail({ po, suppliers, articles, canWrite, close, onChanged }) {
  const [error, setError] = useState("");
  const done = () => {
    close();
    onChanged();
  };
  const canReceive = canWrite && ["ordered", "partial"].includes(po.status);

  return (
    <>
      <p className="summary">
        <span>{t("Statut :")} <Badge map={PO_STATUS} value={po.status} /></span>
        <span>{t("Fournisseur :")} <strong>{po.supplier_name}</strong></span>
        <span>{t("Date :")} <strong>{formatDate(po.order_date)}</strong></span>
        {po.expected_date && (
          <span>{t("Prévue le")} <strong>{formatDate(po.expected_date)}</strong></span>
        )}
      </p>

      <DataTable columns={lineColumns} rows={po.lines} />
      <p className="total">{t("Total :")} {formatMoney(po.total_cost)}</p>

      {po.deliveries?.length > 0 && (
        <section className="panel" style={{ maxWidth: "none", marginTop: "1.25rem" }}>
          <h3 className="panel__title">{t("Livraisons liées")}</h3>
          <ul className="plain-list">
            {po.deliveries.map((d) => (
              <li key={d.id}>{d.reference} · {formatDate(d.delivery_date)}</li>
            ))}
          </ul>
        </section>
      )}

      <Alert messages={error} />
      <div className="form-actions">
        <ActionButton variant="default" onAction={() => purchaseOrdersApi.downloadPdf(po)} onError={setError}>
          Télécharger le bon (PDF)
        </ActionButton>
        {canReceive && (
          <FormButton label="Réceptionner" {...receiveFormProps(po)} onSaved={done} />
        )}
        {canWrite && po.status === "ordered" && (
          <FormButton
            variant="default"
            label="Modifier"
            title={t("Modifier {reference}", { reference: po.reference })}
            wide
            fields={poFields({ suppliers, articles, po })}
            initialValues={{
              ...po,
              lines: po.lines.map((l) => makeLine({ article: l.article, quantity: String(l.quantity), unit_cost: l.unit_cost })),
            }}
            onSubmit={(values) => purchaseOrdersApi.update(po.id, values)}
            onSaved={done}
          />
        )}
        {canWrite && po.status === "partial" && (
          <ActionButton
            variant="default"
            confirm="Clôturer cette commande ? Le reste ne sera plus attendu."
            onAction={() => purchaseOrdersApi.close(po.id)}
            onDone={done}
            onError={setError}
          >
            Clôturer la commande
          </ActionButton>
        )}
        <span className="spacer" />
        {canWrite && po.status === "ordered" && (
          <ActionButton
            variant="danger"
            confirm="Annuler ce bon de commande ?"
            onAction={() => purchaseOrdersApi.cancel(po.id)}
            onDone={done}
            onError={setError}
          >
            Annuler la commande
          </ActionButton>
        )}
      </div>
    </>
  );
}

export default function PurchaseOrdersPage() {
  const suppliers = useItems(suppliersApi.list, ACTIVE);
  const articles = useItems(articlesApi.list, ACTIVE);

  return (
    <CrudPage
      api={purchaseOrdersApi}
      module="inventory"
      columns={columns}
      filters={[
        { name: "search", label: "Rechercher", placeholder: "Référence ou fournisseur" },
        { name: "status", label: "Statut", type: "select", options: optionsFromMap(PO_STATUS) },
      ]}
      createForm={{
        label: "Nouvelle commande",
        wide: true,
        fields: poFields({ suppliers, articles }),
        submitLabel: "Créer le bon de commande",
      }}
      rowActions={(po, { reload, canWrite }) => (
        <ModalButton variant="link" label="Ouvrir" title={t("Bon de commande {reference}", { reference: po.reference })} wide>
          {(close) => (
            <PurchaseOrderDetail
              po={po}
              suppliers={suppliers}
              articles={articles}
              canWrite={canWrite}
              close={close}
              onChanged={reload}
            />
          )}
        </ModalButton>
      )}
      empty="Aucun bon de commande pour le moment."
      emptyFiltered="Aucun bon de commande ne correspond à ces filtres."
    />
  );
}