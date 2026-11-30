// Cache de session des réponses GET : évite d'interroger l'API (donc la base de données)
// à chaque ouverture de page.
//
// - Les réponses sont gardées en mémoire et dans sessionStorage : elles survivent à un
//   rafraîchissement de la page mais disparaissent à la fermeture de l'onglet.
// - Une réponse vide (liste sans résultat, null...) n'est jamais mise en cache : on
//   redemande à l'API la fois suivante.
// - Toute écriture réussie (POST, PUT, PATCH, DELETE) vide le cache, de même que la
//   connexion et la déconnexion (voir client.js et AuthContext.jsx).

const PREFIX = "miniErp.cache:";

// Durée de vie d'une entrée en millisecondes ; null = valable pour toute la session.
export const CACHE_TTL_MS = null;

const memory = new Map();
let generation = 0;

function safe(fn, fallback = null) {
  try {
    return fn();
  } catch {
    return fallback;
  }
}

/** Vrai pour une réponse sans donnée utile : rien, tableau vide, page paginée vide, count à 0. */
export function isEmptyPayload(data) {
  if (data === null || data === undefined || data === "") return true;
  if (Array.isArray(data)) return data.length === 0;
  if (typeof data === "object") {
    if (Array.isArray(data.results)) return data.results.length === 0;
    if (typeof data.count === "number" && data.count === 0) return true;
    return Object.keys(data).length === 0;
  }
  return false;
}

const expired = (entry) => CACHE_TTL_MS !== null && Date.now() - entry.at > CACHE_TTL_MS;

export const responseCache = {
  // Change à chaque vidage : une réponse partie avant un vidage ne doit pas être mise en cache.
  get generation() {
    return generation;
  },

  get(key) {
    let raw = memory.get(key);
    if (raw === undefined) {
      raw = safe(() => sessionStorage.getItem(PREFIX + key));
      if (raw === null) return undefined;
      memory.set(key, raw);
    }
    const entry = safe(() => JSON.parse(raw));
    if (!entry || expired(entry)) {
      this.delete(key);
      return undefined;
    }
    return entry.data;
  },

  set(key, data) {
    if (isEmptyPayload(data)) return;
    const raw = safe(() => JSON.stringify({ at: Date.now(), data }));
    if (raw === null) return;
    memory.set(key, raw);
    // sessionStorage peut être plein ou indisponible : le cache mémoire suffit alors.
    safe(() => sessionStorage.setItem(PREFIX + key, raw));
  },

  delete(key) {
    memory.delete(key);
    safe(() => sessionStorage.removeItem(PREFIX + key));
  },

  clear() {
    generation += 1;
    memory.clear();
    safe(() => {
      Object.keys(sessionStorage)
        .filter((k) => k.startsWith(PREFIX))
        .forEach((k) => sessionStorage.removeItem(k));
    });
  },
};
