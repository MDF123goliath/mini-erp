import { useCallback } from "react";

import { articlesApi, categoriesApi, OPTIONS_PARAMS } from "../../api/inventory.js";
import { ActiveBadge } from "../../components/Badge.jsx";
import Alert from "../../components/Alert.jsx";
import CrudPage from "../../components/CrudPage.jsx";
import DataTable from "../../components/DataTable.jsx";
import FormButton from "../../components/FormButton.jsx";
import ModalButton from "../../components/ModalButton.jsx";
import { toOptions } from "../../components/options.js";
import { useItems } from "../../hooks/useList.js";
import { useResourceList } from "../../hooks/useResourceList.js";
import { formatMoney } from "../../utils/format.js";
import { dateColumn, detailColumns } from "./movementColumns.jsx";
import { t } from "../../i18n/index.js";

const columns = [
  { key: "sku", header: "Référence" },
  { key: "name", header: "Nom", sub: (a) => a.category_name },
  {
    key: "current_stock",
    header: "Stock",
    align: "end",
    render: (a) => (
      <>
        {a.current_stock} {a.unit} {a.is_low_stock && a.is_active && <span className="badge badge--warn">{t("Stock bas")}</span>}
      </>
    ),
  },
  { key: "sale_price", header: "Prix de vente", align: "end", format: formatMoney },
  { key: "is_active", header: "Statut", render: (a) => <ActiveBadge value={a.is_active} /> },
];

function articleFields(categories) {
  return [
    { name: "sku", label: "Référence", required: true, maxLength: 50 },
    { name: "name", label: "Nom", required: true, maxLength: 200 },
    { name: "category", label: "Catégorie", type: "select", numeric: true, nullable: true, emptyLabel: "Aucune", options: toOptions(categories) },
    { name: "unit", label: "Unité", required: true, maxLength: 20, defaultValue: t("pièce") },
    { name: "purchase_price", label: "Prix d'achat", type: "number", min: 0, step: "0.01", required: true, defaultValue: "0" },
    { name: "sale_price", label: "Prix de vente", type: "number", min: 0, step: "0.01", required: true, defaultValue: "0" },
    { name: "alert_threshold", label: "Seuil d'alerte", type: "number", min: 0, step: 1, numeric: true, required: true, defaultValue: "0", hint: "Alerte « stock bas » quand le stock atteint ce seuil." },
    { name: "description", label: "Description", type: "textarea" },
    { name: "is_active", label: "Article actif (proposé dans les livraisons)", type: "checkbox", defaultValue: true },
  ];
}

const adjustFields = [
  { name: "quantity", label: "Variation", type: "number", step: 1, numeric: true, required: true, hint: "Positive pour ajouter (+10), négative pour retirer (-3)." },
  { name: "note", label: "Motif", maxLength: 500, placeholder: "Inventaire, casse, correction…" },
];

function AdjustStockButton({ article, onSaved }) {
  const summary = (values) => {
    const delta = Number(values.quantity);
    const valid = values.quantity !== "" && Number.isInteger(delta) && delta !== 0;
    return (
      <p className="summary">
        <span>
          {t("Stock actuel :")} <strong>{article.current_stock} {article.unit}</strong>
        </span>
        {valid && (
          <span>
            {t("Après ajustement :")} <strong className={article.current_stock + delta < 0 ? "negative" : ""}>{article.current_stock + delta}</strong>
          </span>
        )}
      </p>
    );
  };

  return (
    <FormButton
      variant="link"
      label="Ajuster le stock"
      title={t("Ajuster le stock : {name}", { name: article.name })}
      fields={adjustFields}
      intro={summary}
      canSubmit={(v) => Number.isInteger(Number(v.quantity)) && Number(v.quantity) !== 0 && article.current_stock + Number(v.quantity) >= 0}
      submitLabel="Enregistrer l'ajustement"
      onSubmit={(values) => articlesApi.adjustStock(article.id, values)}
      onSaved={onSaved}
    />
  );
}

function ArticleHistory({ article }) {
  const fetcher = useCallback((params) => articlesApi.movements(article.id, params), [article.id]);
  const list = useResourceList(fetcher);
  return (
    <>
      <Alert messages={list.error} />
      <DataTable
        columns={[dateColumn, ...detailColumns]}
        rows={list.rows}
        loading={list.loading}
        empty="Aucun mouvement pour cet article."
        page={list.page}
        count={list.count}
        onPageChange={list.setPage}
      />
    </>
  );
}

export default function ArticlesPage() {
  const categories = useItems(categoriesApi.list, OPTIONS_PARAMS);
  const fields = articleFields(categories);

  return (
    <CrudPage
      api={articlesApi}
      module="inventory"
      columns={columns}
      filters={[
        { name: "search", label: "Rechercher", placeholder: "Référence ou nom" },
        { name: "category", label: "Catégorie", type: "select", emptyLabel: "Toutes", options: toOptions(categories) },
        { name: "low_stock", label: "Stock bas uniquement", type: "checkbox" },
      ]}
      params={{ ordering: "name" }}
      createForm={{ label: "Nouvel article", fields }}
      editForm={(article) => ({
        title: "Modifier l'article",
        fields,
        initialValues: article,
        children: <p className="field__hint">{t("Le stock ne se modifie que par une livraison ou un ajustement.")}</p>,
      })}
      rowActions={(article, { reload, canWrite }) => (
        <>
          <ModalButton variant="link" label="Historique" title={t("Historique : {name}", { name: article.name })} wide>
            <ArticleHistory article={article} />
          </ModalButton>
          {canWrite && <AdjustStockButton article={article} onSaved={reload} />}
        </>
      )}
      empty="Aucun article pour le moment. Créez le premier avec « Nouvel article »."
      emptyFiltered="Aucun article ne correspond à ces filtres."
    />
  );
}
