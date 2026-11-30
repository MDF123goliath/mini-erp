import { useState } from "react";

import { useResourceList } from "../hooks/useResourceList.js";
import { useAuth } from "../features/auth/AuthContext.jsx";
import ActionButton from "./ActionButton.jsx";
import Alert from "./Alert.jsx";
import DataTable from "./DataTable.jsx";
import FilterBar from "./FilterBar.jsx";
import FormButton from "./FormButton.jsx";

const EMPTY_FILTER_VALUE = (filter) => filter.defaultValue ?? (filter.type === "checkbox" ? false : "");

/**
 * Page de gestion complète d'une ressource : filtres, tableau paginé, bouton de création,
 * boutons Modifier / Supprimer sur chaque ligne. Elle s'adapte à ce qu'on lui décrit :
 * sans createForm il n'y a pas de bouton de création, sans editForm pas de « Modifier », etc.
 *
 * api          : { list, create?, update?, remove? }
 * module       : clé du module (inventory, sales, hr, settings) pour les droits écriture / suppression
 * columns      : colonnes du DataTable
 * filters      : champs du FilterBar
 * params       : paramètres fixes de la liste (ex. { ordering: "name" })
 * createForm   : { label, title?, fields, initialValues?, submitLabel?, wide?, onSubmit?, ...props du Form }
 * editForm(row): même forme, pour modifier une ligne (onSubmit par défaut : api.update(row.id, valeurs))
 * editable(row) / deletable(row) : masquent Modifier / Supprimer pour certaines lignes
 * deleteConfirm(row) : message de confirmation ; active le bouton Supprimer (si le rôle a le droit)
 * rowActions(row, { reload, setActionError, canWrite, canDelete }) : boutons supplémentaires
 * toolbar      : contenu (ou fonction(contexte)) ajouté dans la barre de filtres, avant le bouton de création
 * empty / emptyFiltered : messages d'un tableau vide
 * children     : contenu (ou fonction(contexte : rows, filters, reload...)) sous le tableau
 */
export default function CrudPage({
  api,
  module,
  columns,
  filters = [],
  params,
  createForm,
  editForm,
  editable,
  deletable,
  deleteConfirm,
  rowActions,
  toolbar,
  empty = "Aucun élément pour le moment.",
  emptyFiltered = "Aucun résultat ne correspond à ces filtres.",
  children,
}) {
  const { hasModule } = useAuth();
  const canWrite = hasModule(module, "write");
  const canDelete = hasModule(module, "delete");
  const [actionError, setActionError] = useState("");

  const list = useResourceList(api.list, {
    initialFilters: Object.fromEntries(filters.map((f) => [f.name, EMPTY_FILTER_VALUE(f)])),
    params,
  });

  const showEdit = canWrite && Boolean(editForm);
  const showDelete = canDelete && Boolean(api.remove) && Boolean(deleteConfirm);
  const context = {
    reload: list.reload,
    setActionError,
    canWrite,
    canDelete,
    rows: list.rows,
    filters: list.filters,
  };

  const actions =
    rowActions || showEdit || showDelete
      ? (row) => (
          <>
            {rowActions?.(row, context)}
            {showEdit && (editable?.(row) ?? true) && (() => {
              const form = editForm(row);
              return (
                <FormButton
                  variant="link"
                  label="Modifier"
                  {...form}
                  onSubmit={form.onSubmit ?? ((values) => api.update(row.id, values))}
                  onSaved={list.reload}
                />
              );
            })()}
            {showDelete && (deletable?.(row) ?? true) && (
              <ActionButton
                variant="link-danger"
                confirm={deleteConfirm(row)}
                onAction={() => api.remove(row.id)}
                onDone={list.reload}
                onError={setActionError}
              >
                Supprimer
              </ActionButton>
            )}
          </>
        )
      : undefined;

  return (
    <>
      <FilterBar filters={filters} values={list.filters} onChange={list.setFilter}>
        {typeof toolbar === "function" ? toolbar(context) : toolbar}
        {canWrite && createForm && (
          <FormButton
            label="Nouveau"
            {...createForm}
            onSubmit={createForm.onSubmit ?? ((payload) => api.create(payload))}
            onSaved={list.reload}
          />
        )}
      </FilterBar>

      <Alert messages={actionError} />
      <DataTable
        columns={columns}
        rows={list.rows}
        loading={list.loading}
        error={list.error}
        empty={list.isFiltered ? emptyFiltered : empty}
        actions={actions}
        page={list.page}
        count={list.count}
        onPageChange={list.setPage}
      />
      {typeof children === "function" ? children(context) : children}
    </>
  );
}
