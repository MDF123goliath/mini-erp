import { suppliersApi } from "../../api/inventory.js";
import { ActiveBadge } from "../../components/Badge.jsx";
import CrudPage from "../../components/CrudPage.jsx";
import { t } from "../../i18n/index.js";

const fields = [
  { name: "name", label: "Nom", required: true, maxLength: 150, full: true },
  { name: "contact_name", label: "Contact", maxLength: 150 },
  { name: "phone", label: "Téléphone", maxLength: 30 },
  { name: "email", label: "E-mail", type: "email", full: true },
  { name: "address", label: "Adresse", type: "textarea" },
  { name: "is_active", label: "Fournisseur actif (proposé dans les livraisons)", type: "checkbox", defaultValue: true },
];

const columns = [
  { key: "name", header: "Nom" },
  { key: "contact_name", header: "Contact" },
  { key: "phone", header: "Téléphone" },
  { key: "email", header: "E-mail" },
  { key: "is_active", header: "Statut", render: (s) => <ActiveBadge value={s.is_active} /> },
];

export default function SuppliersPage() {
  return (
    <CrudPage
      api={suppliersApi}
      module="inventory"
      columns={columns}
      filters={[{ name: "search", label: "Rechercher", placeholder: "Nom, contact, e-mail, téléphone" }]}
      params={{ ordering: "name" }}
      createForm={{ label: "Nouveau fournisseur", fields }}
      editForm={(supplier) => ({ title: "Modifier le fournisseur", fields, initialValues: supplier })}
      deleteConfirm={(supplier) => t("Supprimer le fournisseur « {name} » ?", { name: supplier.name })}
      empty="Aucun fournisseur pour le moment."
      emptyFiltered="Aucun fournisseur ne correspond à cette recherche."
    />
  );
}
