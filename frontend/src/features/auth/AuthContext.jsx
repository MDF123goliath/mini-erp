import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

import { authApi } from "../../api/auth.js";
import { responseCache } from "../../api/cache.js";
import { SESSION_EXPIRED_EVENT } from "../../api/client.js";
import { tokenStorage } from "../../api/tokenStorage.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  // Tant qu'on vérifie un jeton existant, on évite de rediriger vers /login.
  const [loading, setLoading] = useState(Boolean(tokenStorage.getAccess()));

  useEffect(() => {
    if (!tokenStorage.getAccess()) return undefined;
    let cancelled = false;
    authApi
      .me()
      .then((profile) => !cancelled && setUser(profile))
      .catch(() => tokenStorage.clear())
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, []);

  // Émis par l'intercepteur Axios quand le rafraîchissement échoue.
  useEffect(() => {
    const onExpired = () => setUser(null);
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired);
  }, []);

  const login = useCallback(async (username, password) => {
    const data = await authApi.login(username, password);
    responseCache.clear(); // données d'une éventuelle session précédente
    tokenStorage.set({ access: data.access, refresh: data.refresh });
    setUser(data.user);
    return data.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      await authApi.logout(tokenStorage.getRefresh());
    } catch {
      // Le jeton est peut-être déjà expiré : on déconnecte quand même localement.
    }
    tokenStorage.clear();
    responseCache.clear();
    setUser(null);
  }, []);

  const hasModule = useCallback(
    (key, action = "read") =>
      user?.modules?.some((m) => m.key === key && m[`can_${action}`]) ?? false,
    [user],
  );

  const value = useMemo(
    () => ({ user, loading, isAuthenticated: Boolean(user), login, logout, hasModule }),
    [user, loading, login, logout, hasModule],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth doit être utilisé dans <AuthProvider>");
  return context;
}
