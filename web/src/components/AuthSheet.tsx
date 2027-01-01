import { useQuery } from "@tanstack/react-query";
import { clsx } from "clsx";
import { AlertCircle, CheckCircle2, Dices, Eye, EyeOff, X } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { ApiProblemError, api, unwrap } from "@/api/client";
import { useAuth } from "@/lib/auth";

const NICK_ADJECTIVES = ["행운", "기분좋은", "반짝", "산뜻", "든든", "맑은", "활기찬", "웃는"];
const NICK_NOUNS = ["다람쥐", "고래", "여우", "참새", "토끼", "고양이", "별빛", "클로버"];

function generateFriendlyNickname(): string {
  const adj = NICK_ADJECTIVES[Math.floor(Math.random() * NICK_ADJECTIVES.length)] ?? "행운";
  const noun = NICK_NOUNS[Math.floor(Math.random() * NICK_NOUNS.length)] ?? "고래";
  const num = Math.floor(Math.random() * 90) + 10;
  return `${adj}${noun}${num}`.slice(0, 12);
}

export function AuthSheet() {
  const { authSheetOpen, authSheetReason, closeAuthSheet, login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [nickname, setNickname] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [nickCheck, setNickCheck] = useState<{
    checkedFor: string;
    available: boolean;
    reason?: string | null;
  } | null>(null);

  const providersQuery = useQuery({
    queryKey: ["auth", "providers"],
    enabled: authSheetOpen,
    queryFn: async () => unwrap(await api.GET("/api/v1/auth/providers")),
    staleTime: 60_000,
  });

  useEffect(() => {
    if (!authSheetOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") closeAuthSheet();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [authSheetOpen, closeAuthSheet]);

  useEffect(() => {
    if (!authSheetOpen || mode !== "register") return;
    const cleaned = nickname.trim();
    if (cleaned.length < 2) {
      setNickCheck(null);
      return;
    }
    const timer = window.setTimeout(async () => {
      try {
        const res = unwrap(
          await api.GET("/api/v1/auth/check-nickname", {
            params: { query: { nickname: cleaned } },
          }),
        );
        setNickCheck({
          checkedFor: cleaned,
          available: res.available,
          reason: res.reason,
        });
      } catch {
        setNickCheck(null);
      }
    }, 300);
    return () => window.clearTimeout(timer);
  }, [authSheetOpen, mode, nickname]);

  if (!authSheetOpen) return null;

  const hasSocial = Boolean(providersQuery.data?.kakao || providersQuery.data?.google);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email.trim(), password);
      } else {
        await register(email.trim(), password, nickname.trim());
      }
      setEmail("");
      setPassword("");
      setNickname("");
      setNickCheck(null);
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

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/50 backdrop-blur-xs sm:items-center sm:p-4">
      <dialog
        open
        aria-label="구나 로그인 및 회원가입"
        className="guna-card relative m-0 max-h-[92dvh] w-full max-w-md overflow-y-auto rounded-b-none rounded-t-3xl p-5 text-[var(--text-primary)] shadow-2xl sm:rounded-3xl sm:p-6"
      >
        <div className="mx-auto mb-3 h-1 w-10 rounded-full bg-[var(--border-strong)] sm:hidden" />

        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3">
            <img src="/icon.svg" alt="" className="h-10 w-10 rounded-xl shadow-xs" />
            <div>
              <p className="text-xs font-bold text-[var(--brand)]">구나</p>
              <h2 className="text-lg font-extrabold tracking-tight">
                {mode === "login" ? "반가워요, 로그인" : "간편 회원가입"}
              </h2>
            </div>
          </div>
          <button
            type="button"
            aria-label="닫기"
            onClick={closeAuthSheet}
            className="inline-flex h-9 w-9 items-center justify-center rounded-xl text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        {authSheetReason && (
          <p className="mt-3 text-xs leading-relaxed text-[var(--text-secondary)]">
            {authSheetReason}
          </p>
        )}

        <div className="mt-4 grid grid-cols-2 rounded-2xl bg-[var(--bg-subtle)] p-1">
          <button
            type="button"
            onClick={() => {
              setMode("login");
              setError(null);
            }}
            className={clsx(
              "min-h-[40px] rounded-xl text-sm font-bold transition-colors",
              mode === "login"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)]",
            )}
          >
            로그인
          </button>
          <button
            type="button"
            onClick={() => {
              setMode("register");
              setError(null);
            }}
            className={clsx(
              "min-h-[40px] rounded-xl text-sm font-bold transition-colors",
              mode === "register"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)]",
            )}
          >
            회원가입
          </button>
        </div>

        {error && (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2 rounded-2xl bg-[var(--danger-soft)] px-3.5 py-2.5 text-xs font-semibold text-[var(--danger)]"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        {hasSocial && (
          <div className="mt-4 space-y-2">
            {providersQuery.data?.kakao && (
              <button
                type="button"
                className="flex min-h-[48px] w-full items-center justify-center rounded-2xl bg-[#FEE500] text-sm font-bold text-[#191919]"
              >
                카카오로 계속하기
              </button>
            )}
            {providersQuery.data?.google && (
              <button
                type="button"
                className="flex min-h-[48px] w-full items-center justify-center rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-surface)] text-sm font-bold text-[var(--text-primary)]"
              >
                구글로 계속하기
              </button>
            )}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-4 space-y-3.5">
          <div>
            <label
              htmlFor="auth-email"
              className="mb-1.5 block text-xs font-bold text-[var(--text-secondary)]"
            >
              이메일
            </label>
            <input
              id="auth-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="guna-input"
            />
          </div>

          {mode === "register" && (
            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <label
                  htmlFor="auth-nickname"
                  className="text-xs font-bold text-[var(--text-secondary)]"
                >
                  닉네임 (2~12자)
                </label>
                <button
                  type="button"
                  onClick={() => setNickname(generateFriendlyNickname())}
                  className="inline-flex items-center gap-1 text-xs font-bold text-[var(--brand)]"
                >
                  <Dices className="h-3.5 w-3.5" aria-hidden="true" />
                  자동 추천
                </button>
              </div>
              <input
                id="auth-nickname"
                type="text"
                required
                minLength={2}
                maxLength={12}
                value={nickname}
                onChange={(e) => setNickname(e.target.value)}
                placeholder="한글, 영문, 숫자"
                className="guna-input"
              />
              {nickCheck && nickCheck.checkedFor === nickname.trim() && (
                <p
                  className={clsx(
                    "mt-1.5 flex items-center gap-1 text-xs font-semibold",
                    nickCheck.available ? "text-[var(--success)]" : "text-[var(--danger)]",
                  )}
                >
                  {nickCheck.available ? (
                    <>
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                      사용할 수 있는 닉네임입니다.
                    </>
                  ) : (
                    <>
                      <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
                      {nickCheck.reason ?? "사용할 수 없는 닉네임입니다."}
                    </>
                  )}
                </p>
              )}
            </div>
          )}

          <div>
            <label
              htmlFor="auth-password"
              className="mb-1.5 block text-xs font-bold text-[var(--text-secondary)]"
            >
              비밀번호 {mode === "register" && "(8자 이상)"}
            </label>
            <div className="relative">
              <input
                id="auth-password"
                type={showPassword ? "text" : "password"}
                required
                minLength={mode === "register" ? 8 : 1}
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="비밀번호 입력"
                className="guna-input pr-12"
              />
              <button
                type="button"
                aria-label={showPassword ? "비밀번호 숨기기" : "비밀번호 보기"}
                onClick={() => setShowPassword((v) => !v)}
                className="absolute top-1/2 right-2 inline-flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-lg text-[var(--text-muted)] hover:text-[var(--text-primary)]"
              >
                {showPassword ? (
                  <EyeOff className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <Eye className="h-4 w-4" aria-hidden="true" />
                )}
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={
              submitting ||
              (mode === "register" &&
                nickCheck !== null &&
                nickCheck.checkedFor === nickname.trim() &&
                !nickCheck.available)
            }
            className="mt-2 inline-flex min-h-[48px] w-full items-center justify-center rounded-2xl bg-[var(--brand)] text-sm font-extrabold text-white transition hover:bg-[var(--brand-strong)] disabled:opacity-50"
          >
            {submitting ? "처리 중..." : mode === "login" ? "로그인" : "가입하기"}
          </button>
        </form>
      </dialog>
    </div>
  );
}
