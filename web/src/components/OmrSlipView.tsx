import { clsx } from "clsx";
import { Check, ChevronLeft, ChevronRight, Copy, SunMedium, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

const GAME_LETTERS = ["A", "B", "C", "D", "E"] as const;
const GRID_CELLS = [
  ...Array.from({ length: 45 }, (_, i) => ({ key: `n-${i + 1}`, value: i + 1 })),
  { key: "pad-1", value: null },
  { key: "pad-2", value: null },
  { key: "pad-3", value: null },
  { key: "pad-4", value: null },
];

interface WakeLockSentinelLike {
  release: () => Promise<void>;
}

function SingleOmrSlip({
  label,
  numbers,
  large,
}: {
  label: string;
  numbers: number[];
  large?: boolean;
}) {
  const picked = new Set(numbers);

  return (
    <div
      className={clsx(
        "rounded-2xl border-2 border-[#f28b82]/70 bg-[#fff8f6] p-2.5 text-[#7f1d1d] shadow-xs dark:border-[#f28b82]/45 dark:bg-[#231919] dark:text-[#fecaca]",
        large && "mx-auto max-w-sm p-4",
      )}
    >
      <div className="mb-2 flex items-center justify-between border-b border-[#f28b82]/50 pb-1.5">
        <div className="flex items-center gap-1.5">
          <span className="inline-flex h-5 w-5 items-center justify-center rounded-sm bg-[#dc2626] text-[11px] font-black text-white">
            {label}
          </span>
          <span className="text-[11px] font-extrabold tracking-tight text-[#b91c1c] dark:text-[#fca5a5]">
            1,000원
          </span>
        </div>
        <span className="font-mono text-[10px] font-bold text-[#b91c1c]/80 tabular-nums dark:text-[#fca5a5]/80">
          {numbers.join(" · ")}
        </span>
      </div>

      <div className={clsx("grid grid-cols-7", large ? "gap-1.5" : "gap-1")}>
        {GRID_CELLS.map((cell) => {
          if (cell.value === null) {
            return (
              <div
                key={`${label}-${cell.key}`}
                className={clsx(large ? "h-9" : "h-6")}
                aria-hidden="true"
              />
            );
          }
          const num = cell.value;
          const isMarked = picked.has(num);
          return (
            <div
              key={`${label}-${cell.key}`}
              data-marked={isMarked ? "true" : "false"}
              aria-label={isMarked ? `${label}게임 ${num}번 마킹` : undefined}
              className={clsx(
                "relative flex items-center justify-center rounded-[5px] border font-mono font-bold tabular-nums transition-colors",
                large ? "h-9 text-xs" : "h-6 text-[10px]",
                isMarked
                  ? "border-slate-900 bg-slate-900 text-white shadow-inner dark:border-white dark:bg-white dark:text-slate-900"
                  : "border-[#f28b82]/55 bg-white text-[#b91c1c] dark:border-[#f28b82]/35 dark:bg-[#1a1313] dark:text-[#fca5a5]/80",
              )}
            >
              {isMarked ? (
                <span className="inline-flex h-[78%] w-[64%] items-center justify-center rounded-full bg-slate-900 text-white dark:bg-white dark:text-slate-900">
                  {num}
                </span>
              ) : (
                num
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function OmrSlipView({
  games,
  title = "실전 OMR 1:1 마킹 뷰",
  subtitle = "종이 용지 A~E 위치 그대로 옮겨 칠해보세요. 마킹할 때 화면이 꺼지지 않도록 유지할 수 있어요.",
  open = true,
  onClose,
  inline = false,
}: {
  games: number[][];
  title?: string;
  subtitle?: string;
  open?: boolean;
  onClose?: () => void;
  inline?: boolean;
}) {
  const sliced = games.slice(0, 5);
  const [viewMode, setViewMode] = useState<"all" | "focus">("all");
  const [focusIdx, setFocusIdx] = useState(0);
  const [copied, setCopied] = useState(false);
  const [wakeActive, setWakeActive] = useState(false);
  const [wakeSupported, setWakeSupported] = useState(false);
  const wakeLockRef = useRef<WakeLockSentinelLike | null>(null);

  useEffect(() => {
    setWakeSupported(typeof navigator !== "undefined" && "wakeLock" in navigator);
  }, []);

  useEffect(() => {
    if (!open || !wakeActive) return;
    let cancelled = false;

    const acquire = async () => {
      try {
        const nav = navigator as Navigator & {
          wakeLock?: { request: (type: "screen") => Promise<WakeLockSentinelLike> };
        };
        if (!nav.wakeLock) return;
        const sentinel = await nav.wakeLock.request("screen");
        if (cancelled) {
          await sentinel.release();
          return;
        }
        wakeLockRef.current = sentinel;
      } catch {
        if (!cancelled) setWakeActive(false);
      }
    };

    void acquire();
    return () => {
      cancelled = true;
      const current = wakeLockRef.current;
      wakeLockRef.current = null;
      if (current) {
        void current.release().catch(() => {});
      }
    };
  }, [open, wakeActive]);

  useEffect(() => {
    if (!open || inline || !onClose) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, inline, onClose]);

  if (!open || sliced.length === 0) return null;

  const safeFocusIdx = Math.min(focusIdx, sliced.length - 1);
  const focusedGame = sliced[safeFocusIdx] ?? [];

  async function handleCopyAll() {
    const text = sliced
      .map((nums, idx) => `${GAME_LETTERS[idx] ?? idx + 1}: ${nums.join(", ")}`)
      .join("\n");
    try {
      await navigator.clipboard?.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  }

  const body = (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-base font-extrabold text-[var(--text-primary)]">{title}</h3>
          <p className="mt-0.5 text-xs text-[var(--text-secondary)]">{subtitle}</p>
        </div>
        {!inline && onClose && (
          <button
            type="button"
            onClick={onClose}
            aria-label="닫기"
            className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        )}
      </div>

      {/* Controls */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="inline-flex rounded-xl bg-[var(--bg-subtle)] p-1">
          <button
            type="button"
            onClick={() => setViewMode("all")}
            className={clsx(
              "rounded-lg px-3 py-1.5 text-xs font-bold transition-colors",
              viewMode === "all"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)]",
            )}
          >
            전체 보기
          </button>
          <button
            type="button"
            onClick={() => setViewMode("focus")}
            className={clsx(
              "rounded-lg px-3 py-1.5 text-xs font-bold transition-colors",
              viewMode === "focus"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)]",
            )}
          >
            1게임 확대
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {wakeSupported && (
            <button
              type="button"
              onClick={() => setWakeActive((v) => !v)}
              aria-pressed={wakeActive}
              className={clsx(
                "inline-flex h-8 items-center gap-1.5 rounded-xl border px-2.5 text-xs font-semibold transition-colors",
                wakeActive
                  ? "border-amber-500/40 bg-[var(--warning-soft)] text-amber-700 dark:text-amber-200"
                  : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)]",
              )}
            >
              <SunMedium className="h-3.5 w-3.5" aria-hidden="true" />
              화면 유지 {wakeActive ? "ON" : "OFF"}
            </button>
          )}
          <button
            type="button"
            onClick={() => {
              void handleCopyAll();
            }}
            className="guna-btn-secondary h-8 px-3 text-xs"
          >
            {copied ? (
              <>
                <Check className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                복사됨
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                번호 복사
              </>
            )}
          </button>
        </div>
      </div>

      {viewMode === "all" ? (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {sliced.map((nums, idx) => {
            const label = GAME_LETTERS[idx] ?? String(idx + 1);
            return (
              <SingleOmrSlip key={`${label}-${nums.join("-")}`} label={label} numbers={nums} />
            );
          })}
        </div>
      ) : (
        <div className="space-y-3">
          <SingleOmrSlip
            label={GAME_LETTERS[safeFocusIdx] ?? String(safeFocusIdx + 1)}
            numbers={focusedGame}
            large
          />
          <div className="flex items-center justify-center gap-3">
            <button
              type="button"
              disabled={safeFocusIdx === 0}
              onClick={() => setFocusIdx((i) => Math.max(0, i - 1))}
              className="guna-btn-secondary h-9 px-3 text-xs disabled:opacity-40"
              aria-label="이전 게임"
            >
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />
              이전
            </button>
            <span className="font-mono text-xs font-bold text-[var(--text-primary)] tabular-nums">
              {GAME_LETTERS[safeFocusIdx] ?? safeFocusIdx + 1} ({safeFocusIdx + 1}/{sliced.length})
            </span>
            <button
              type="button"
              disabled={safeFocusIdx >= sliced.length - 1}
              onClick={() => setFocusIdx((i) => Math.min(sliced.length - 1, i + 1))}
              className="guna-btn-secondary h-9 px-3 text-xs disabled:opacity-40"
              aria-label="다음 게임"
            >
              다음
              <ChevronRight className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      )}
    </div>
  );

  if (inline) {
    return <section className="guna-card p-4 sm:p-5">{body}</section>;
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-3 backdrop-blur-xs sm:p-6">
      <dialog
        open
        aria-label={title}
        className="relative m-0 max-h-[90vh] w-full max-w-4xl overflow-y-auto rounded-3xl border border-[var(--border-strong)] bg-[var(--bg-surface)] p-4 text-[var(--text-primary)] shadow-2xl sm:p-6"
      >
        {body}
      </dialog>
    </div>
  );
}
