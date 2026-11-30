import axios from "axios";

import { getLanguage } from "../i18n/index.js";
import { responseCache } from "./cache.js";
import { tokenStorage } from "./tokenStorage.js";

export const API_URL = import.meta.env.VITE_API_URL || "/api";
export const SESSION_EXPIRED_EVENT = "miniErp:session-expired";

export const api = axios.create({
  baseURL: API_URL,
  headers: { "Content-Type": "application/json" },
});

// Ajoute le jeton d'accès à chaque requête.
api.interceptors.request.use((config) => {
  const token = tokenStorage.getAccess();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  config.headers["Accept-Language"] = getLanguage(); // le serveur peut répondre dans la langue choisie
  return config;
});

// ---------- Cache de session des GET ----------
// Désactivable pour une requête : api.get(url, { cache: false }) force un appel à l'API.
const isCacheable = (config) =>
  config.method?.toLowerCase() === "get" &&
  config.cache !== false &&
  !config.url?.includes("/auth/") &&
  (!config.responseType || config.responseType === "json");

// Requêtes GET en cours : deux demandes identiques simultanées (ex. React en développement
// qui monte deux fois un composant) ne donnent qu'un seul appel à l'API.
const inflight = new Map();
const clone = (data) => JSON.parse(JSON.stringify(data));

api.interceptors.request.use((config) => {
  if (!isCacheable(config)) return config;
  const key = api.getUri(config);
  const answer = (data) => ({
    data,
    status: 200,
    statusText: "OK",
    headers: {},
    config: { ...config, fromCache: true },
    request: {},
  });

  const data = responseCache.get(key);
  if (data !== undefined) {
    // Réponse déjà connue : on court-circuite la requête réseau.
    config.adapter = async () => answer(data);
    return config;
  }

  const pending = inflight.get(key);
  if (pending) {
    config.adapter = async () => answer(clone((await pending).data));
    return config;
  }

  const network = axios.getAdapter(config.adapter ?? api.defaults.adapter);
  const generation = responseCache.generation;
  config.cacheGeneration = generation;
  // La demande est enregistrée dès maintenant (et non au départ de l'appel réseau),
  // pour que la requête identique qui suit la retrouve.
  let settle;
  let fail;
  const request = new Promise((resolve, reject) => {
    settle = resolve;
    fail = reject;
  });
  inflight.set(key, request);
  const done = () => inflight.delete(key);
  request.then(done, done);
  config.adapter = (cfg) => {
    network(cfg).then(settle, fail);
    return request;
  };
  return config;
});

api.interceptors.response.use((response) => {
  const { config } = response;
  if (config.method?.toLowerCase() !== "get") {
    responseCache.clear(); // une écriture a réussi : les données en cache sont périmées
  } else if (
    isCacheable(config) &&
    !config.fromCache &&
    config.cacheGeneration === responseCache.generation
  ) {
    responseCache.set(api.getUri(config), response.data);
  }
  return response;
});

const PUBLIC_ENDPOINTS = ["/auth/login/", "/auth/refresh/"];
let refreshPromise = null;

async function refreshAccessToken() {
  const refresh = tokenStorage.getRefresh();
  if (!refresh) throw new Error("Aucun jeton de rafraîchissement");
  // axios "nu" : évite de repasser dans les intercepteurs (boucle infinie).
  const { data } = await axios.post(`${API_URL}/auth/refresh/`, { refresh });
  tokenStorage.set({ access: data.access, refresh: data.refresh ?? refresh });
  return data.access;
}

// Sur un 401, tente un rafraîchissement (un seul à la fois), puis rejoue la requête.
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    const isUnauthorized = error.response?.status === 401;
    const isPublic = PUBLIC_ENDPOINTS.some((path) => original?.url?.includes(path));

    if (!isUnauthorized || !original || original._retry || isPublic) {
      return Promise.reject(error);
    }
    original._retry = true;

    try {
      refreshPromise = refreshPromise ?? refreshAccessToken().finally(() => {
        refreshPromise = null;
      });
      const access = await refreshPromise;
      original.headers.Authorization = `Bearer ${access}`;
      return api(original);
    } catch {
      tokenStorage.clear();
      responseCache.clear();
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
      return Promise.reject(error);
    }
  },
);
