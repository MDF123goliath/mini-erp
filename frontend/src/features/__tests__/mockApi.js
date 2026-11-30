import { fixtures } from "./fixtures.js";

// Faux client HTTP : les GET répondent avec les données de fixtures.js, les écritures réussissent.
export const api = { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() };

let overrides = {};

export function resetApi() {
  overrides = {};
  api.get.mockReset().mockImplementation(async (url) => {
    const data = url in overrides ? overrides[url] : fixtures[url];
    if (data === undefined) throw new Error(`Aucune donnée simulée pour GET ${url}`);
    return { data };
  });
  for (const method of ["post", "patch", "delete"]) api[method].mockReset().mockResolvedValue({ data: {} });
}

/** Remplace la réponse d'une URL pour un test : override("/hr/attendance/", { count: 1, results: [...] }) */
export const override = (url, data) => {
  overrides[url] = data;
};

export const clientMock = { api, API_URL: "/api", SESSION_EXPIRED_EVENT: "test:expired" };

export const permissions = { write: true, delete: true };
export const me = { id: 1, username: "admin", first_name: "Awa", full_name: "Awa Admin", modules: [] };
export const authMock = {
  useAuth: () => ({
    user: me,
    isAuthenticated: true,
    hasModule: (_module, action = "read") => (action === "write" ? permissions.write : action === "delete" ? permissions.delete : true),
  }),
};
