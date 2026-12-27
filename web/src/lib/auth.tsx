import { api, setAccessToken, unwrap } from "@/api/client";
import type { components } from "@/api/schema";
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";

export type UserProfile = components["schemas"]["UserProfileResponse"];
export type BadgeProfile = components["schemas"]["BadgeProfileSchema"];
export type OAuthProvider = "kakao" | "google";

interface AuthContextValue {
  user: UserProfile | null;
  isBootstrapping: boolean;
  authModalOpen: boolean;
  authModalReason: string | null;
  oauthNotice: string | null;
  loginWithEmail: (email: string, password: string) => Promise<UserProfile>;
  registerWithEmail: (email: string, password: string, nickname: string) => Promise<UserProfile>;
  startOAuth: (provider: OAuthProvider) => Promise<void>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<UserProfile | null>;
  setUser: (user: UserProfile | null) => void;
  openAuthModal: (reason?: string) => void;
  closeAuthModal: () => void;
  clearOAuthNotice: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [isBootstrapping, setIsBootstrapping] = useState(true);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authModalReason, setAuthModalReason] = useState<string | null>(null);
  const [oauthNotice, setOauthNotice] = useState<string | null>(null);
  const didBootstrapRef = useRef(false);

  const openAuthModal = useCallback((reason?: string) => {
    setAuthModalReason(reason ?? null);
    setOauthNotice(null);
    setAuthModalOpen(true);
  }, []);

  const closeAuthModal = useCallback(() => {
    setAuthModalOpen(false);
    setAuthModalReason(null);
  }, []);

  const clearOAuthNotice = useCallback(() => setOauthNotice(null), []);

  const refreshProfile = useCallback(async (): Promise<UserProfile | null> => {
    try {
      const profile = unwrap(await api.GET("/api/v1/users/me"));
      setUser(profile);
      return profile;
    } catch {
      return null;
    }
  }, []);

  useEffect(() => {
    if (didBootstrapRef.current) return;
    didBootstrapRef.current = true;

    let cancelled = false;
    async function bootstrap() {
      const match = window.location.pathname.match(/^\/auth\/callback\/(kakao|google)$/);
      if (match) {
        const provider = match[1] as OAuthProvider;
        const params = new URLSearchParams(window.location.search);
        const code = params.get("code");
        const state = params.get("state");
        window.history.replaceState({}, document.title, "/");
        if (code && state) {
          try {
            const data = unwrap(
              await api.POST("/api/v1/auth/oauth/{provider}/callback", {
                params: { path: { provider } },
                body: { code, state },
              }),
            );
            setAccessToken(data.access_token);
            if (!cancelled) setUser(data.user);
            if (!cancelled) setIsBootstrapping(false);
            return;
          } catch (err) {
            if (!cancelled) {
              const message =
                err instanceof Error ? err.message : "소셜 로그인을 완료하지 못했습니다.";
              setOauthNotice(message);
              setAuthModalOpen(true);
            }
          }
        }
      }

      try {
        const res = await api.POST("/api/v1/auth/refresh");
        if (res.data) {
          setAccessToken(res.data.access_token);
          if (!cancelled) setUser(res.data.user);
        }
      } catch {
        // Guest session is expected when no refresh cookie exists.
      } finally {
        if (!cancelled) setIsBootstrapping(false);
      }
    }

    bootstrap();
    return () => {
      cancelled = true;
    };
  }, []);

  const loginWithEmail = useCallback(async (email: string, password: string) => {
    const data = unwrap(await api.POST("/api/v1/auth/login", { body: { email, password } }));
    setAccessToken(data.access_token);
    setUser(data.user);
    setAuthModalOpen(false);
    setAuthModalReason(null);
    return data.user;
  }, []);

  const registerWithEmail = useCallback(
    async (email: string, password: string, nickname: string) => {
      const data = unwrap(
        await api.POST("/api/v1/auth/register", { body: { email, password, nickname } }),
      );
      setAccessToken(data.access_token);
      setUser(data.user);
      setAuthModalOpen(false);
      setAuthModalReason(null);
      return data.user;
    },
    [],
  );

  const startOAuth = useCallback(async (provider: OAuthProvider) => {
    const data = unwrap(
      await api.GET("/api/v1/auth/oauth/{provider}/authorize", {
        params: { path: { provider } },
      }),
    );
    window.location.assign(data.authorize_url);
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.POST("/api/v1/auth/logout");
    } finally {
      setAccessToken(null);
      setUser(null);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isBootstrapping,
        authModalOpen,
        authModalReason,
        oauthNotice,
        loginWithEmail,
        registerWithEmail,
        startOAuth,
        logout,
        refreshProfile,
        setUser,
        openAuthModal,
        closeAuthModal,
        clearOAuthNotice,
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
