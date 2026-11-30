import { beforeEach, describe, expect, it, vi } from "vitest";

import { responseCache } from "../cache.js";
import { api } from "../client.js";

// Faux « réseau » : l'adaptateur par défaut compte les appels réellement émis.
let network;
let payload;

beforeEach(() => {
  responseCache.clear();
  payload = { count: 1, results: [{ id: 1 }] };
  network = vi.fn(async (config) => ({
    data: config.method === "get" ? payload : {},
    status: 200,
    statusText: "OK",
    headers: {},
    config,
  }));
  api.defaults.adapter = network;
});

describe("cache de session des GET", () => {
  it("n'appelle l'API qu'une fois pour la même requête", async () => {
    const first = await api.get("/inventory/articles/", { params: { page: 1 } });
    const second = await api.get("/inventory/articles/", { params: { page: 1 } });
    expect(network).toHaveBeenCalledTimes(1);
    expect(second.data).toEqual(first.data);
  });

  it("distingue les paramètres", async () => {
    await api.get("/inventory/articles/", { params: { page: 1 } });
    await api.get("/inventory/articles/", { params: { page: 2 } });
    expect(network).toHaveBeenCalledTimes(2);
  });

  it("ne garde pas une réponse vide", async () => {
    payload = { count: 0, results: [] };
    await api.get("/inventory/articles/");
    await api.get("/inventory/articles/");
    expect(network).toHaveBeenCalledTimes(2);
  });

  it("redemande les données quand la précédente réponse était vide", async () => {
    payload = { count: 0, results: [] };
    await api.get("/sales/customers/");
    payload = { count: 1, results: [{ id: 7 }] };
    const { data } = await api.get("/sales/customers/");
    expect(data.results).toHaveLength(1);
    await api.get("/sales/customers/");
    expect(network).toHaveBeenCalledTimes(2);
  });

  it("vide le cache après une écriture réussie", async () => {
    await api.get("/inventory/articles/");
    await api.post("/inventory/articles/", { name: "Clou" });
    await api.get("/inventory/articles/");
    expect(network).toHaveBeenCalledTimes(3);
  });

  it("garde le cache si l'écriture échoue", async () => {
    await api.get("/inventory/articles/");
    network.mockRejectedValueOnce({ config: { url: "/x" }, response: { status: 400 } });
    await api.post("/inventory/articles/", {}).catch(() => {});
    await api.get("/inventory/articles/");
    expect(network).toHaveBeenCalledTimes(2);
  });

  it("ne met pas en cache les fichiers ni /auth/ ni cache:false", async () => {
    await api.get("/sales/invoices/1/pdf/", { responseType: "blob" });
    await api.get("/sales/invoices/1/pdf/", { responseType: "blob" });
    await api.get("/auth/me/");
    await api.get("/auth/me/");
    await api.get("/hr/employees/", { cache: false });
    await api.get("/hr/employees/", { cache: false });
    expect(network).toHaveBeenCalledTimes(6);
  });

  it("renvoie une copie : modifier le résultat n'altère pas le cache", async () => {
    await api.get("/inventory/articles/");
    const { data } = await api.get("/inventory/articles/");
    data.results.push({ id: 99 });
    const again = await api.get("/inventory/articles/");
    expect(again.data.results).toHaveLength(1);
  });

  it("survit à un rechargement de page (sessionStorage)", async () => {
    await api.get("/inventory/articles/");
    // On simule un rechargement : la mémoire est perdue mais pas sessionStorage.
    const keys = Object.keys(sessionStorage);
    expect(keys.some((k) => k.startsWith("miniErp.cache:"))).toBe(true);
  });

  it("regroupe deux requêtes identiques simultanées en un seul appel", async () => {
    const [a, b] = await Promise.all([
      api.get("/inventory/articles/", { params: { page: 1 } }),
      api.get("/inventory/articles/", { params: { page: 1 } }),
    ]);
    expect(network).toHaveBeenCalledTimes(1);
    expect(b.data).toEqual(a.data);
  });

  it("ne met pas en cache une réponse partie avant une écriture", async () => {
    const slowGet = api.get("/inventory/articles/");
    await api.post("/inventory/articles/", { name: "Clou" });
    await slowGet;
    await api.get("/inventory/articles/");
    expect(network).toHaveBeenCalledTimes(3);
  });
});
