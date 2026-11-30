import { categoriesApi, OPTIONS_PARAMS } from "../../api/inventory.js";
import CrudPage from "../../components/CrudPage.jsx";
import { toOptions } from "../../components/options.js";
import { useItems } from "../../hooks/useList.js";
import { t } from "../../i18n/index.js";

const columns = [
  { key: "name", header: "Nom" },
  { key: "parent_name", header: "Catégorie parente" },
];

export default function CategoriesPage() {
  const all = useItems(categoriesApi.list, OPTIONS_PARAMS);

  // Une catégorie ne peut pas être son propre parent : on l'exclut des choix.
  const fields = (current) => [
    { name: "name", label: "Nom", required: true, maxLength: 100, full: true },
    {
      name: "parent",
      label: "Catégorie parente",
      type: "select",
      numeric: true,
      nullable: true,
      emptyLabel: "Aucune",
      options: toOptions(all.filter((c) => c.id !== current?.id)),
      full: true,
    },
  ];

  return (
    <CrudPage
      api={categoriesApi}
      module="inventory"
      columns={columns}
      params={OPTIONS_PARAMS}
      createForm={{ label: "Nouvelle catégorie", fields: fields() }}
      editForm={(category) => ({ title: "Modifier la catégorie", fields: fields(category), initialValues: category })}
      deleteConfirm={(category) => t("Supprimer la catégorie « {name} » ? Ses articles seront conservés sans catégorie.", { name: category.name })}
      empty="Aucune catégorie pour le moment."
    />
  );
}
