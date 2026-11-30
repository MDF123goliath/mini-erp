import { useCallback, useEffect, useState } from "react";

import { apiError } from "../api/errors.js";

/**
 * Charge une ressource paginée. `fetcher` doit être une fonction stable
 * (définie hors du composant ou mémorisée) qui reçoit les paramètres.
 */
export function useList(fetcher, params = {}) {
  const [state, setState] = useState({ data: null, loading: true, error: "" });
  const [version, setVersion] = useState(0);
  const key = JSON.stringify(params);

  useEffect(() => {
    let cancelled = false;
    setState((previous) => ({ ...previous, loading: true, error: "" }));
    fetcher(JSON.parse(key))
      .then((data) => !cancelled && setState({ data, loading: false, error: "" }))
      .catch(
        (error) =>
          !cancelled && setState({ data: null, loading: false, error: apiError(error) }),
      );
    return () => {
      cancelled = true;
    };
  }, [fetcher, key, version]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  return { ...state, reload };
}

/** Éléments d'une ressource pour remplir une liste déroulante (tableau vide tant que ça charge). */
export function useItems(fetcher, params = {}) {
  const { data } = useList(fetcher, params);
  return Array.isArray(data) ? data : (data?.results ?? []);
}
