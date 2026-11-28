import { createContext, useCallback, useContext, useEffect, useState } from "react";
import api, { tokenStore } from "../services/api";

const AuthCtx = createContext(null);
export const useAuth = () => useContext(AuthCtx);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(!!tokenStore.get());

  const logout = useCallback(() => { tokenStore.clear(); setUser(null); }, []);

  useEffect(() => {
    if (!tokenStore.get()) return;
    api.get("/api/auth/me").then((r) => setUser(r.data)).catch(() => tokenStore.clear()).finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    window.addEventListener("intellina:unauthorized", logout);
    return () => window.removeEventListener("intellina:unauthorized", logout);
  }, [logout]);

  const authenticate = async (path, body) => {
    const { data } = await api.post(path, body);
    tokenStore.set(data.access_token);
    setUser(data.user);
  };

  const value = {
    user, loading, logout, setUser,
    login: (email, password) => authenticate("/api/auth/login", { email, password }),
    register: (name, email, password) => authenticate("/api/auth/register", { name, email, password }),
  };
  return <AuthCtx.Provider value={value}>{children}</AuthCtx.Provider>;
}
