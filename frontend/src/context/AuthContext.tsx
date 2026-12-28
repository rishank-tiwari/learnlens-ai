import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import { setCsrfToken, setUnauthorizedHandler } from "@/lib/api-client";
import {
  fetchSessionApi,
  loginApi,
  logoutApi,
  registerTeacherApi,
  type AuthUser,
} from "@/services/auth-api";

export interface AuthContextValue {
  user: AuthUser | null;
  isAuthenticated: boolean;
  isAdmin: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<AuthUser>;
  register: (fullName: string, email: string, password: string) => Promise<AuthUser>;
  logout: () => Promise<void>;
  refreshSession: () => Promise<void>;
  setUser: (user: AuthUser | null) => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const clearAuthState = useCallback(() => {
    setCsrfToken(null);
    setUser(null);
    queryClient.clear();
  }, [queryClient]);

  const refreshSession = useCallback(async () => {
    try {
      const session = await fetchSessionApi();
      setUser(session.user);
    } catch {
      clearAuthState();
    } finally {
      setIsLoading(false);
    }
  }, [clearAuthState]);

  useEffect(() => {
    setUnauthorizedHandler(clearAuthState);
    void refreshSession();
    return () => {
      setUnauthorizedHandler(null);
    };
  }, [clearAuthState, refreshSession]);

  const login = useCallback(
    async (email: string, password: string): Promise<AuthUser> => {
      const session = await loginApi({ email, password });
      queryClient.clear();
      setUser(session.user);
      return session.user;
    },
    [queryClient]
  );

  const register = useCallback(
    async (fullName: string, email: string, password: string): Promise<AuthUser> => {
      const session = await registerTeacherApi({ fullName, email, password });
      queryClient.clear();
      setUser(session.user);
      return session.user;
    },
    [queryClient]
  );

  const logout = useCallback(async () => {
    try {
      await logoutApi();
    } finally {
      clearAuthState();
    }
  }, [clearAuthState]);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isAuthenticated: Boolean(user),
      isAdmin: user?.role === "ADMIN",
      isLoading,
      login,
      register,
      logout,
      refreshSession,
      setUser,
    }),
    [user, isLoading, login, register, logout, refreshSession]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return ctx;
}
