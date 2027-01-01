import { clsx } from "clsx";
import { Lock, X } from "lucide-react";
import { useEffect, useState } from "react";

export interface OmrGame {
  game_label: string;
  numbers: number[];
}

interface OmrSheetProps {
  open: boolean;
  round: number;
  games: OmrGame[];
  onClose: () => void;
}

const ALL_NUMBERS = Array.from({ length: 45 }, (_, i) => i + 1);

export function OmrSheet({ open, round, games, onClose }: OmrSheetProps) {
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [wakeLocked, setWakeLocked] = useState(false);

  useEffect(() => {
    if (!open) return;
    setSelectedIdx(0);
  }, [open]);

  useEffect(() => {
    if (!open || typeof navigator === "undefined" || !("wakeLock" in navigator)) {
      return;
    }
    let sentinel: WakeLockSentinel | null = null;
    let active = true;
    navigator.wakeLock
      .request("screen")
      .then((s) => {
        if (!active) {
          void s.release();
          return;
        }
        sentinel = s;
        setWakeLocked(true);
      })
      .catch(() => {
        setWakeLocked(false);
      });
    return () => {
      active = false;
      setWakeLocked(false);
      if (sentinel) void sentinel.release();
    };
  }, [open]);

  if (!open || games.length === 0) return null;
  const activeGame = games[selectedIdx] ?? games[0];
  if (!activeGame) return null;
  const markedSet = new Set(activeGame.numbers);

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/55 p-0 backdrop-blur-xs sm:items-center sm:p-4"
      role="dialog"
      aria-modal="true"
      aria-label="OMR 1:1 마킹 가이드"
    >
      <div className="w-full max-w-md rounded-t-3xl bg-[var(--bg-surface)] p-5 shadow-xl sm:rounded-3xl">
        <div className="flex items-center justify-between border-b border-[var(--border-default)] pb-3">
          <div>
            <p className="text-xs font-bold text-[var(--brand)]">제 {round}회 마킹 가이드</p>
            <h3 className="text-lg font-extrabold">실전 OMR 1:1 마킹</h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="OMR 닫기"
            className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-[var(--bg-subtle)] text-[var(--text-secondary)]"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {/* Game tabs */}
        <div className="mt-3 flex gap-1.5 overflow-x-auto pb-1">
          {games.map((g, idx) => (
            <button
              key={g.game_label}
              type="button"
              onClick={() => setSelectedIdx(idx)}
              className={clsx(
                "min-w-[52px] rounded-xl px-3 py-2 text-sm font-extrabold transition-colors",
                idx === selectedIdx
                  ? "bg-[var(--brand)] text-white"
                  : "bg-[var(--bg-subtle)] text-[var(--text-secondary)]",
              )}
            >
              {g.game_label}
            </button>
          ))}
        </div>

        {/* Physical OMR 7-column layout */}
        <div className="mt-4 rounded-2xl border-2 border-[#f04452]/55 bg-[#fff9f9] p-4 dark:bg-[#1e1819]">
          <div className="mb-3 flex items-center justify-between">
            <span className="rounded-md bg-[#f04452] px-2 py-0.5 text-xs font-black text-white">
              {activeGame.game_label}
            </span>
            <span className="text-xs font-bold text-[#f04452]">
              {activeGame.numbers.join(" · ")}
            </span>
          </div>
          <div className="grid grid-cols-7 gap-2">
            {ALL_NUMBERS.map((num) => {
              const marked = markedSet.has(num);
              return (
                <div
                  key={num}
                  data-marked={marked ? "true" : "false"}
                  className={clsx(
                    "flex h-9 items-center justify-center rounded-lg border text-xs font-extrabold tabular-nums",
                    marked
                      ? "border-[#111827] bg-[#111827] text-white shadow-sm dark:border-white dark:bg-white dark:text-[#111827]"
                      : "border-[#f04452]/35 text-[#f04452]",
                  )}
                >
                  {num}
                </div>
              );
            })}
          </div>
        </div>

        <div className="mt-4 flex items-center justify-between text-xs text-[var(--text-muted)]">
          <span className="inline-flex items-center gap-1">
            <Lock className="h-3.5 w-3.5" aria-hidden="true" />
            {wakeLocked ? "화면 꺼짐 방지 켜짐" : "복권방 용지를 보며 그대로 칠하세요"}
          </span>
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl bg-[var(--bg-subtle)] px-4 py-2 text-xs font-bold text-[var(--text-primary)]"
          >
            닫기
          </button>
        </div>
      </div>
    </div>
  );
}
