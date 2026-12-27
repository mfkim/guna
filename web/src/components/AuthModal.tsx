import { ApiProblemError } from "@/api/client";
import { useAuth } from "@/lib/auth";
import { clsx } from "clsx";
import { AlertCircle, X } from "lucide-react";
import { type FormEvent, useState } from "react";

export function AuthModal() {
  const {
    authModalOpen,
    authModalReason,
    oauthNotice,
    closeAuthModal,
    clearOAuthNotice,
    loginWithEmail,
    registerWithEmail,
    startOAuth,
  } = useAuth();

  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [nickname, setNickname] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!authModalOpen) return null;

  async function handleSubmit(ev: FormEvent) {
    ev.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await loginWithEmail(email.trim(), password);
      } else {
        await registerWithEmail(email.trim(), password, nickname.trim());
      }
      setEmail("");
      setPassword("");
      setNickname("");
    } catch (err) {
      if (err instanceof ApiProblemError) {
        setError(err.detail);
      } else if (err instanceof Error) {
        setError(err.message);
      } else {
        setError("요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSocial(provider: "kakao" | "google") {
    setError(null);
    clearOAuthNotice();
    try {
      await startOAuth(provider);
    } catch (err) {
      if (err instanceof ApiProblemError && err.status === 503) {
        setError(
          provider === "kakao"
            ? "카카오 소셜 로그인 키가 아직 서버에 설정되지 않았습니다. 이메일로 먼저 시작해 주세요."
            : "구글 소셜 로그인 키가 아직 서버에 설정되지 않았습니다. 이메일로 먼저 시작해 주세요.",
        );
      } else if (err instanceof Error) {
        setError(err.message);
      } else {
        setError("소셜 로그인을 시작하지 못했습니다.");
      }
    }
  }

  return (
    <dialog
      open
      className="fixed inset-0 z-50 m-0 flex h-full w-full max-w-none items-end justify-center border-0 bg-black/50 p-0 backdrop-blur-xs sm:items-center sm:p-4"
      aria-label="구나 로그인 및 회원가입"
    >
      <div className="guna-card relative max-h-[92vh] w-full max-w-md overflow-y-auto rounded-b-none rounded-t-3xl p-5 sm:rounded-3xl sm:p-6">
        <div className="mx-auto mb-3 h-1 w-10 rounded-full bg-[var(--border-strong)] sm:hidden" />

        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-xs font-semibold text-[var(--brand)]">구나 (guna)</p>
            <h2 className="mt-0.5 text-xl font-extrabold tracking-tight text-[var(--text-primary)]">
              {mode === "login" ? "1초 만에 시작하기" : "새 계정 만들기"}
            </h2>
            <p className="mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">
              {authModalReason ?? "기록을 기기 간에 백업하고, 당첨 인증 배지와 칭호를 모아보세요."}
            </p>
          </div>
          <button
            type="button"
            aria-label="닫기"
            onClick={closeAuthModal}
            className="rounded-xl p-2 text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        {(error || oauthNotice) && (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2 rounded-xl border border-rose-500/30 bg-[var(--danger-soft)] px-3.5 py-2.5 text-xs text-rose-700 dark:text-rose-200"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error ?? oauthNotice}</span>
          </div>
        )}

        {/* Social 1-click buttons */}
        <div className="mt-4 grid gap-2.5">
          <button
            type="button"
            onClick={() => handleSocial("kakao")}
            className="flex h-11 w-full items-center justify-center gap-2 rounded-xl bg-[#FEE500] text-sm font-bold text-[#191919] transition-transform hover:brightness-95 active:scale-[0.985]"
          >
            <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-[#191919] text-[10px] font-black text-[#FEE500]">
              K
            </span>
            카카오로 1초 로그인
          </button>
          <button
            type="button"
            onClick={() => handleSocial("google")}
            className="guna-btn-secondary h-11 w-full text-sm font-semibold"
          >
            <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-[var(--bg-subtle)] text-[11px] font-extrabold text-[#4285F4]">
              G
            </span>
            Google로 계속하기
          </button>
        </div>

        <div className="my-5 flex items-center gap-3">
          <span className="h-px flex-1 bg-[var(--border-default)]" />
          <span className="text-[11px] font-medium text-[var(--text-muted)]">또는 이메일</span>
          <span className="h-px flex-1 bg-[var(--border-default)]" />
        </div>

        {/* Mode toggle */}
        <div className="mb-4 grid grid-cols-2 rounded-xl bg-[var(--bg-subtle)] p-1">
          <button
            type="button"
            onClick={() => {
              setMode("login");
              setError(null);
            }}
            className={clsx(
              "rounded-lg py-2 text-xs font-bold transition-colors",
              mode === "login"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)]",
            )}
          >
            이메일 로그인
          </button>
          <button
            type="button"
            onClick={() => {
              setMode("register");
              setError(null);
            }}
            className={clsx(
              "rounded-lg py-2 text-xs font-bold transition-colors",
              mode === "register"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)]",
            )}
          >
            회원가입
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <label
              htmlFor="guna-auth-email"
              className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]"
            >
              이메일
            </label>
            <input
              id="guna-auth-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@example.com"
              className="guna-input"
            />
          </div>

          {mode === "register" && (
            <div>
              <label
                htmlFor="guna-auth-nickname"
                className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]"
              >
                닉네임 (2~20자)
              </label>
              <input
                id="guna-auth-nickname"
                type="text"
                required
                minLength={2}
                maxLength={20}
                value={nickname}
                onChange={(e) => setNickname(e.target.value)}
                placeholder="행운의구나"
                className="guna-input"
              />
            </div>
          )}

          <div>
            <label
              htmlFor="guna-auth-password"
              className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]"
            >
              비밀번호 {mode === "register" && "(8자 이상)"}
            </label>
            <input
              id="guna-auth-password"
              type="password"
              required
              minLength={mode === "register" ? 8 : 1}
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="guna-input"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="guna-btn-primary mt-2 h-11 w-full text-sm"
          >
            {submitting ? "처리 중..." : mode === "login" ? "로그인" : "가입하고 시작하기"}
          </button>
        </form>
      </div>
    </dialog>
  );
}
