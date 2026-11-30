// Stockage des jetons JWT dans localStorage.
// Compromis : simple et persistant, mais exposé en cas de faille XSS.
// Pour un durcissement, passer le refresh token dans un cookie HttpOnly.
const ACCESS = "miniErp.access";
const REFRESH = "miniErp.refresh";

function safe(fn, fallback = null) {
  try {
    return fn();
  } catch {
    return fallback;
  }
}

export const tokenStorage = {
  getAccess: () => safe(() => localStorage.getItem(ACCESS)),
  getRefresh: () => safe(() => localStorage.getItem(REFRESH)),
  set({ access, refresh }) {
    safe(() => {
      localStorage.setItem(ACCESS, access);
      if (refresh) localStorage.setItem(REFRESH, refresh);
    });
  },
  clear() {
    safe(() => {
      localStorage.removeItem(ACCESS);
      localStorage.removeItem(REFRESH);
    });
  },
};
