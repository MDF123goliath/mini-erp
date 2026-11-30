import { movementsApi } from "../../api/inventory.js";
import CrudPage from "../../components/CrudPage.jsx";
import { dateColumn, detailColumns } from "./movementColumns.jsx";

const TYPES = [
  { value: "in_delivery", label: "Livraison reçue" },
  { value: "adjustment", label: "Ajustement" },
  { value: "out_sale", label: "Vente" },
  { value: "reservation", label: "Réservation" },
  { value: "release", label: "Libération" },
];

const columns = [
  dateColumn,
  { key: "article", header: "Article", accessor: (m) => m.article_name, sub: (m) => m.article_sku },
  ...detailColumns,
];

export default function MovementsPage() {
  return (
    <CrudPage
      api={movementsApi}
      module="inventory"
      columns={columns}
      filters={[
        { name: "search", label: "Rechercher", placeholder: "Article, référence ou note" },
        { name: "movement_type", label: "Type de mouvement", type: "select", options: TYPES },
      ]}
      params={{ ordering: "-created_at" }}
      empty="Aucun mouvement de stock."
      emptyFiltered="Aucun mouvement ne correspond à ces filtres."
    />
  );
}
