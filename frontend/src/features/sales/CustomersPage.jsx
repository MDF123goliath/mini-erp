import CrudPage from "../../components/CrudPage.jsx";
import { customersApi } from "../../api/sales.js";
import { t } from "../../i18n/index.js";

const fields = [
  { name: "name", label: "Nom", required: true, maxLength: 150, full: true },
  { name: "phone", label: "Téléphone", maxLength: 30 },
  { name: "email", label: "E-mail", type: "email" },
  { name: "address", label: "Adresse", type: "textarea" },
];

const columns = [
  { key: "name", header: "Nom" },
  { key: "phone", header: "Téléphone" },
  { key: "email", header: "E-mail" },
];

export default function CustomersPage() {
  return (
    <CrudPage
      api={customersApi}
      module="sales"
      columns={columns}
      filters={[{ name: "search", label: "Rechercher", placeholder: "Nom, e-mail ou téléphone" }]}
      params={{ ordering: "name" }}
      createForm={{ label: "Nouveau client", fields }}
      editForm={(customer) => ({ title: "Modifier le client", fields, initialValues: customer })}
      deleteConfirm={(customer) => t("Supprimer le client « {name} » ? Ses ventes sont conservées.", { name: customer.name })}
      empty="Aucun client pour le moment. Les ventes peuvent aussi se faire sans client."
      emptyFiltered="Aucun client ne correspond à cette recherche."
    />
  );
}
