import { clsx } from "clsx";
import { LogIn, LogOut, Monitor, Moon, Sun, X } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { ApiProblemError } from "@/api/client";
import { useAuth } from "@/lib/auth";
import { type ThemeMode, useTheme } from "@/lib/theme";

const THEME_OPTIONS: ReadonlyArray<{ id: ThemeMode; label: string; icon: typeof Sun }> = [
  { id: "light", label: "라이트", icon: Sun },
  { id: "dark", label: "다크", icon: Moon },
  { id: "system", label: "시스템", icon: Monitor },
];

export function ProfileSheet() {
  const { user, profileSheetOpen, closeProfileSheet, openAuthSheet, logout, updateNickname } =
    useAuth();
  const { mode, setMode } = useTheme();
  const [nickInput, setNickInput] = useState(user?.nickname ?? "");
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<{ tone: "ok" | "err"; text: string } | null>(null);

  useEffect(() => {
    if (profileSheetOpen && user) {
      setNickInput(user.nickname);
      setMsg(null);
    }
  }, [profileSheetOpen, user]);

  useEffect(() => {
    if (!profileSheetOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") closeProfileSheet();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [profileSheetOpen, closeProfileSheet]);

  if (!profileSheetOpen) return null;

  async function handleSaveNickname(e: FormEvent) {
    e.preventDefault();
    setMsg(null);
    setSaving(true);
    try {
      await updateNickname(nickInput.trim());
      setMsg({ tone: "ok", text: "닉네임이 변경되었습니다." });
    } catch (err) {
      setMsg({
        tone: "err",
        text: err instanceof ApiProblemError ? err.detail : "닉네임 변경에 실패했습니다.",
      });
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/50 backdrop-blur-xs sm:items-center sm:p-4">
      <dialog
        open
        aria-label="내 계정 및 설정"
        className="guna-card relative m-0 w-full max-w-md rounded-b-none rounded-t-3xl p-5 text-[var(--text-primary)] shadow-2xl sm:rounded-3xl sm:p-6"
      >
        <div className="mx-auto mb-3 h-1 w-10 rounded-full bg-[var(--border-strong)] sm:hidden" />

        <div className="flex items-center justify-between">
          <h2 className="text-lg font-extrabold tracking-tight">내 계정 · 설정</h2>
          <button
            type="button"
            aria-label="닫기"
            onClick={closeProfileSheet}
            className="inline-flex h-9 w-9 items-center justify-center rounded-xl text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <div className="mt-4 space-y-5">
          {user ? (
            <>
              <div className="flex items-center gap-3 rounded-2xl bg-[var(--bg-subtle)] p-4">
                <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-[#111827] text-base font-black text-white">
                  {user.nickname.slice(0, 1)}
                </div>
                <div className="min-w-0">
                  <p className="truncate text-base font-extrabold">{user.nickname}</p>
                  {user.email && (
                    <p className="truncate text-xs text-[var(--text-secondary)]">{user.email}</p>
                  )}
                </div>
              </div>

              <form onSubmit={handleSaveNickname} className="space-y-2">
                <label
                  htmlFor="profile-nickname"
                  className="block text-xs font-bold text-[var(--text-secondary)]"
                >
                  닉네임 변경
                </label>
                <div className="flex gap-2">
                  <input
                    id="profile-nickname"
                    type="text"
                    required
                    minLength={2}
                    maxLength={12}
                    value={nickInput}
                    onChange={(e) => setNickInput(e.target.value)}
                    className="guna-input flex-1"
                  />
                  <button
                    type="submit"
                    disabled={saving || nickInput.trim() === user.nickname}
                    className="min-h-[44px] shrink-0 rounded-2xl bg-[var(--brand)] px-4 text-sm font-bold text-white disabled:opacity-50"
                  >
                    저장
                  </button>
                </div>
                {msg && (
                  <p
                    className={clsx(
                      "text-xs font-semibold",
                      msg.tone === "ok" ? "text-[var(--success)]" : "text-[var(--danger)]",
                    )}
                  >
                    {msg.text}
                  </p>
                )}
              </form>
            </>
          ) : (
            <button
              type="button"
              onClick={() => openAuthSheet("로그인하면 기록이 안전하게 보관됩니다.")}
              className="flex min-h-[48px] w-full items-center justify-center gap-2 rounded-2xl bg-[var(--brand)] text-sm font-extrabold text-white"
            >
              <LogIn className="h-4 w-4" aria-hidden="true" />
              로그인 / 회원가입
            </button>
          )}

          <div className="space-y-2">
            <p className="text-xs font-bold text-[var(--text-secondary)]">화면 테마</p>
            <div className="grid grid-cols-3 gap-2">
              {THEME_OPTIONS.map((opt) => {
                const Icon = opt.icon;
                const active = mode === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setMode(opt.id)}
                    className={clsx(
                      "flex min-h-[44px] items-center justify-center gap-1.5 rounded-2xl border text-xs font-bold transition-colors",
                      active
                        ? "border-[var(--brand)] bg-[var(--brand-soft)] text-[var(--brand)]"
                        : "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)]",
                    )}
                  >
                    <Icon className="h-4 w-4" aria-hidden="true" />
                    {opt.label}
                  </button>
                );
              })}
            </div>
          </div>

          {user && (
            <button
              type="button"
              onClick={() => void logout()}
              className="flex min-h-[46px] w-full items-center justify-center gap-2 rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-surface)] text-sm font-bold text-[var(--danger)]"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              로그아웃
            </button>
          )}
        </div>
      </dialog>
    </div>
  );
}
