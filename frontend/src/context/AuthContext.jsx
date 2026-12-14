import { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  authApi,
  getStoredToken,
  setStoredToken,
  setUnauthorizedHandler,
} from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sessionNotice, setSessionNotice] = useState("");

  const clearSession = useCallback((notice = "") => {
    setStoredToken(null);
    setUser(null);
    if (notice) {
      setSessionNotice(notice);
    }
  }, []);

  useEffect(() => {
    setUnauthorizedHandler((notice) => {
      clearSession(notice);
    });
    return () => setUnauthorizedHandler(null);
  }, [clearSession]);

  useEffect(() => {
    let active = true;
    async function restoreSession() {
      const token = getStoredToken();
      if (!token) {
        if (active) setLoading(false);
        return;
      }
      try {
        const me = await authApi.me();
        if (active) {
          setUser(me);
        }
      } catch {
        if (active) {
          clearSession();
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    restoreSession();
    return () => {
      active = false;
    };
  }, [clearSession]);

  const login = useCallback(async ({ email, password }) => {
    const data = await authApi.login({ email, password });
    setStoredToken(data.access_token);
    setUser(data.user);
    setSessionNotice("");
    return data.user;
  }, []);

  const register = useCallback(async (payload) => {
    return authApi.register(payload);
  }, []);

  const logout = useCallback(async () => {
    try {
      if (getStoredToken()) {
        await authApi.logout();
      }
    } catch {
      // Clear local session even if token was already expired/revoked
    } finally {
      clearSession("");
    }
  }, [clearSession]);

  const role = user?.role || null;
  const canManageContacts = role === "Vendor" || role === "Partner";
  const canExportCsv = role === "Vendor" || role === "Partner";

  const value = {
    user,
    role,
    isAuthenticated: Boolean(user),
    loading,
    sessionNotice,
    clearSessionNotice: () => setSessionNotice(""),
    canManageContacts,
    canExportCsv,
    login,
    register,
    logout,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}
