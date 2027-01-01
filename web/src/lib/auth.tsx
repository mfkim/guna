import { createContext, type ReactNode, useCallback, useContext, useEffect, useState } from "react";
import { api, setAccessToken, unwrap } from "@/api/client";
import type { components } from "@/api/schema";

export type UserProfile = components["schemas"]["UserProfileResponse"];

interface AuthContextValue {
  user: UserProfile | null;
  ready: boolean;
  authSheetOpen: boolean;
  authSheetReason: string | null;
  profileSheetOpen: boolean;
  openAuthSheet: (reason?: string) => void;
  closeAuthSheet: () => void;
  openProfileSheet: () => void;
  closeProfileSheet: () => void;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, nickname: string) => Promise<void>;
  logout: () => Promise<void>;
  updateNickname: (nickname: string) => Promise<UserProfile>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [ready, setReady] = useState(false);
  const [authSheetOpen, setAuthSheetOpen] = useState(false);
  const [authSheetReason, setAuthSheetReason] = useState<string | null>(null);
  const [profileSheetOpen, setProfileSheetOpen] = useState(false);

  useEffect(() => {
    let active = true;
    const silentRefresh = async () => {
      try {
        const res = await api.POST("/api/v1/auth/refresh");
        if (!active) return;
        if (res.data) {
          setAccessToken(res.data.access_token);
          setUser(res.data.user);
        } else {
          setAccessToken(null);
          setUser(null);
        }
      } catch {
        if (active) {
          setAccessToken(null);
          setUser(null);
        }
      } finally {
        if (active) setReady(true);
      }
    };
    void silentRefresh();
    return () => {
      active = false;
    };
  }, []);

  const openAuthSheet = useCallback((reason?: string) => {
    setProfileSheetOpen(false);
    setAuthSheetReason(reason ?? null);
    setAuthSheetOpen(true);
  }, []);

  const closeAuthSheet = useCallback(() => {
    setAuthSheetOpen(false);
    setAuthSheetReason(null);
  }, []);

  const openProfileSheet = useCallback(() => {
    setAuthSheetOpen(false);
    setProfileSheetOpen(true);
  }, []);

  const closeProfileSheet = useCallback(() => {
    setProfileSheetOpen(false);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const data = unwrap(await api.POST("/api/v1/auth/login", { body: { email, password } }));
    setAccessToken(data.access_token);
    setUser(data.user);
    setAuthSheetOpen(false);
    setAuthSheetReason(null);
  }, []);

  const register = useCallback(async (email: string, password: string, nickname: string) => {
    const data = unwrap(
      await api.POST("/api/v1/auth/register", { body: { email, password, nickname } }),
    );
    setAccessToken(data.access_token);
    setUser(data.user);
    setAuthSheetOpen(false);
    setAuthSheetReason(null);
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.POST("/api/v1/auth/logout");
    } finally {
      setAccessToken(null);
      setUser(null);
      setProfileSheetOpen(false);
    }
  }, []);

  const updateNickname = useCallback(async (nickname: string) => {
    const updated = unwrap(await api.PATCH("/api/v1/users/me", { body: { nickname } }));
    setUser(updated);
    return updated;
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        ready,
        authSheetOpen,
        authSheetReason,
        profileSheetOpen,
        openAuthSheet,
        closeAuthSheet,
        openProfileSheet,
        closeProfileSheet,
        login,
        register,
        logout,
        updateNickname,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
