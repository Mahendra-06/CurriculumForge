import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch, clearStoredTokens, getApiBase, getStoredTokens, setStoredTokens } from "../../api/client";

const AuthContext = createContext(null);

let warmupStarted = false;

export function warmUpBackend() {
  if (warmupStarted) return;
  warmupStarted = true;
  fetch(`${getApiBase()}/health`, { method: "GET", keepalive: true }).catch(() => {});
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [darkMode, setDarkMode] = useState(() => localStorage.getItem("cf_theme") === "dark");

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) {
      root.classList.add("dark");
      localStorage.setItem("cf_theme", "dark");
    } else {
      root.classList.remove("dark");
      localStorage.setItem("cf_theme", "light");
    }
  }, [darkMode]);

  useEffect(() => {
    const { access } = getStoredTokens();
    if (!access) {
      warmUpBackend();
      setLoading(false);
      return;
    }
    apiFetch("/auth/me")
      .then((u) => setUser(u))
      .catch(() => clearStoredTokens())
      .finally(() => setLoading(false));
  }, []);

  const login = useCallback(async (email, password, role) => {
    const payload = role ? { email, password, role } : { email, password };
    const data = await apiFetch("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setStoredTokens(data.access_token, data.refresh_token);
    setUser(data.user);
    return data.user;
  }, []);

  const register = useCallback(async (name, email, password, role = "educator") => {
    const data = await apiFetch("/auth/register", {
      method: "POST",
      body: JSON.stringify({ name, email, password, role }),
    });
    setStoredTokens(data.access_token, data.refresh_token);
    setUser(data.user);
    return data.user;
  }, []);

  const loginWithGoogle = useCallback(async (idToken, mode = "auto", role = "educator") => {
    const data = await apiFetch("/auth/google", {
      method: "POST",
      body: JSON.stringify({ id_token: idToken, mode, role }),
    });
    setStoredTokens(data.access_token, data.refresh_token);
    setUser(data.user);
    return data.user;
  }, []);

  const logout = useCallback(async () => {
    const { refresh } = getStoredTokens();
    if (refresh) {
      try {
        await apiFetch("/auth/logout", {
          method: "POST",
          body: JSON.stringify({ refresh_token: refresh }),
        });
      } catch {
        // ignore logout network errors
      }
    }
    clearStoredTokens();
    setUser(null);
  }, []);

  const toggleDarkMode = useCallback(() => setDarkMode((prev) => !prev), []);

  return (
    <AuthContext.Provider
      value={{ user, loading, login, register, loginWithGoogle, logout, darkMode, toggleDarkMode }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
