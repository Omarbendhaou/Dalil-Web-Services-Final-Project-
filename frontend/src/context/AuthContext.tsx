import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import {
  clearAuthSession,
  dalilApi,
  getStoredUser,
  hasAccessToken,
  tryRefreshSession,
} from "../lib/apiClient";
import type { User } from "../types/api";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (email: string, password: string, fullName?: string) => Promise<User>;
  completeOAuth: (
    provider: "google" | "github",
    code: string,
    state: string,
    redirectUri: string
  ) => Promise<User>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  changePassword: (currentPassword: string, newPassword: string) => Promise<void>;
  deleteAccount: (password?: string) => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(() => getStoredUser());
  const [loading, setLoading] = useState<boolean>(() => Boolean(getStoredUser()));

  const refreshUser = useCallback(async () => {
    const existing = getStoredUser();
    if (!existing) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      if (!hasAccessToken()) {
        await tryRefreshSession();
      }
      const me = await dalilApi.getMe();
      setUser(me);
      window.localStorage.setItem("dalil_user", JSON.stringify(me));
    } catch {
      clearAuthSession();
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  const login = useCallback(async (email: string, password: string) => {
    const res = await dalilApi.login(email, password);
    setUser(res.user);
    return res.user;
  }, []);

  const register = useCallback(
    async (email: string, password: string, fullName?: string) => {
      const res = await dalilApi.register(email, password, fullName);
      setUser(res.user);
      return res.user;
    },
    []
  );

  const completeOAuth = useCallback(
    async (
      provider: "google" | "github",
      code: string,
      state: string,
      redirectUri: string
    ) => {
      const res = await dalilApi.completeOAuth(provider, code, state, redirectUri);
      setUser(res.user);
      return res.user;
    },
    []
  );

  const logout = useCallback(async () => {
    await dalilApi.logout();
    setUser(null);
  }, []);

  const changePassword = useCallback(
    async (currentPassword: string, newPassword: string) => {
      const res = await dalilApi.changePassword(currentPassword, newPassword);
      setUser(res.user);
    },
    []
  );

  const deleteAccount = useCallback(async (password?: string) => {
    await dalilApi.deleteMyAccount(password);
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        login,
        register,
        completeOAuth,
        logout,
        refreshUser,
        changePassword,
        deleteAccount,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
