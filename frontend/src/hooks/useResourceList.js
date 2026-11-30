import { useCallback, useMemo, useState } from "react";

import { useDebounce } from "./useDebounce.js";
import { useList } from "./useList.js";

// Ne garde que les filtres renseignés (une case décochée ou un champ vide n'est pas envoyé).
const clean = (params) =>
  Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== "" && value !== null && value !== undefined && value !== false),
  );

/**
 * Liste paginée avec filtres : gère la page, les filtres (recherche différée de 300 ms),
 * le retour à la page 1 quand un filtre change, et le rechargement.
 *
 * fetcher : fonction stable (ex. api.list) ; initialFilters : { search: "", status: "" } ;
 * params : paramètres fixes (ex. { ordering: "name" }).
 */
export function useResourceList(fetcher, { initialFilters = {}, params = {} } = {}) {
  const [filters, setFilters] = useState(initialFilters);
  const [page, setPage] = useState(1);
  const search = useDebounce(filters.search ?? "");

  const setFilter = useCallback((name, value) => {
    setFilters((current) => ({ ...current, [name]: value }));
    setPage(1);
  }, []);

  const fixed = JSON.stringify(params);
  const query = useMemo(
    () => clean({ ...JSON.parse(fixed), ...filters, search, page }),
    [fixed, filters, search, page],
  );
  const { data, loading, error, reload } = useList(fetcher, query);

  return {
    rows: data?.results ?? [],
    count: data?.count,
    loading,
    error,
    reload,
    page,
    setPage,
    filters,
    setFilter,
    // Vrai quand un filtre a été modifié par rapport à sa valeur de départ (sert au message « aucun résultat »).
    isFiltered: Object.entries(filters).some(
      ([name, value]) => value !== initialFilters[name] && value !== "" && value !== false && value !== null,
    ),
  };
}
