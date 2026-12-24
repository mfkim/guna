import type { BadgeProfile } from "@/lib/auth";
import { formatKrw } from "@/lib/format";
import { clsx } from "clsx";
import { Trophy } from "lucide-react";

const RING_CLASS: Record<string, string> = {
  none: "badge-ring-none",
  emerald: "badge-ring-emerald",
  sapphire_blue: "badge-ring-sapphire_blue",
  gold_glow: "badge-ring-gold_glow",
  violet_platinum: "badge-ring-violet_platinum",
  prism_diamond: "badge-ring-prism_diamond",
};

const SIZE_MAP = {
  sm: { outer: "h-9 w-9 p-[2px]", inner: "text-xs" },
  md: { outer: "h-11 w-11 p-[2.5px]", inner: "text-sm" },
  lg: { outer: "h-16 w-16 p-[3px]", inner: "text-xl" },
} as const;

export function BadgeAvatar({
  nickname,
  avatarUrl,
  frameCode = "none",
  size = "md",
}: {
  nickname: string;
  avatarUrl?: string | null;
  frameCode?: string;
  size?: "sm" | "md" | "lg";
}) {
  const s = SIZE_MAP[size];
  const initial = nickname.trim().charAt(0).toUpperCase() || "구";
  const ring = RING_CLASS[frameCode] ?? RING_CLASS.none;

  return (
    <span
      className={clsx(
        "inline-flex shrink-0 items-center justify-center rounded-full",
        s.outer,
        ring,
      )}
    >
      <span className="flex h-full w-full items-center justify-center overflow-hidden rounded-full bg-[var(--bg-surface)] font-bold text-[var(--text-primary)]">
        {avatarUrl ? (
          <img src={avatarUrl} alt={`${nickname} 프로필`} className="h-full w-full object-cover" />
        ) : (
          <span className={s.inner}>{initial}</span>
        )}
      </span>
    </span>
  );
}

export function CompactBadgeTags({
  compactRankTag,
  compactTotalTag,
  bestRank,
}: {
  compactRankTag?: string | null;
  compactTotalTag?: string | null;
  bestRank?: number | null;
}) {
  if (!compactRankTag && !compactTotalTag) return null;

  const rankTone =
    bestRank === 1
      ? "bg-purple-500/15 text-purple-700 dark:text-purple-300 border-purple-500/30"
      : bestRank === 2
        ? "bg-violet-500/15 text-violet-700 dark:text-violet-300 border-violet-500/30"
        : bestRank === 3
          ? "bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30"
          : bestRank === 4
            ? "bg-sky-500/15 text-sky-700 dark:text-sky-300 border-sky-500/30"
            : "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30";

  return (
    <span className="inline-flex flex-wrap items-center gap-1">
      {compactRankTag && (
        <span
          className={clsx(
            "inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-bold tabular-nums",
            rankTone,
          )}
        >
          {compactRankTag}
        </span>
      )}
      {compactTotalTag && (
        <span className="inline-flex items-center rounded-full border border-[var(--border-strong)] bg-[var(--bg-subtle)] px-2 py-0.5 text-[11px] font-semibold text-[var(--text-secondary)] tabular-nums">
          {compactTotalTag}
        </span>
      )}
    </span>
  );
}

export function BadgeProgressCard({ badge }: { badge: BadgeProfile }) {
  return (
    <div className="guna-card space-y-4 p-4 sm:p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold text-[var(--brand)]">QR 당첨 인증 칭호</p>
          <h3 className="mt-0.5 text-lg font-extrabold tracking-tight text-[var(--text-primary)]">
            {badge.current_title_label}
          </h3>
          <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
            {badge.frame_label}
            {badge.representative_badge ? ` · 대표 배지 ${badge.representative_badge}` : ""}
          </p>
        </div>
        <span className="inline-flex h-10 w-10 items-center justify-center rounded-2xl bg-[var(--brand-soft)] text-[var(--brand)]">
          <Trophy className="h-5 w-5" aria-hidden="true" />
        </span>
      </div>

      {/* Rank breakdown */}
      <div className="grid grid-cols-5 gap-2">
        {[1, 2, 3, 4, 5].map((rank) => {
          const count = badge.rank_counts[String(rank)] ?? 0;
          return (
            <div
              key={rank}
              className={clsx(
                "rounded-xl border px-2 py-2.5 text-center",
                count > 0
                  ? "border-[var(--brand-border)] bg-[var(--brand-soft)]"
                  : "border-[var(--border-default)] bg-[var(--bg-subtle)]",
              )}
            >
              <p className="text-[11px] font-medium text-[var(--text-secondary)]">{rank}등</p>
              <p className="mt-0.5 font-mono text-sm font-bold text-[var(--text-primary)] tabular-nums">
                {count}
              </p>
            </div>
          );
        })}
      </div>

      {/* Title progress */}
      <div className="space-y-2">
        <div className="flex items-center justify-between text-xs">
          <span className="font-semibold text-[var(--text-secondary)]">
            {badge.next_title_label
              ? `다음 칭호 '${badge.next_title_label}'까지 ${badge.wins_to_next_title}회 남음`
              : "최고 칭호 달성 완료!"}
          </span>
          <span className="font-mono font-bold text-[var(--brand)] tabular-nums">
            {badge.progress_pct.toFixed(0)}%
          </span>
        </div>
        <div className="h-2 overflow-hidden rounded-full bg-[var(--bg-subtle)]">
          <div
            className="h-full rounded-full bg-[var(--brand)] transition-all duration-300"
            style={{ width: `${Math.min(100, Math.max(0, badge.progress_pct))}%` }}
          />
        </div>
      </div>

      <div className="flex items-center justify-between border-t border-[var(--border-default)] pt-3 text-xs">
        <span className="text-[var(--text-secondary)]">인증 누적 당첨금 (세후)</span>
        <span className="font-mono text-sm font-bold text-[var(--text-primary)] tabular-nums">
          {formatKrw(badge.total_verified_net_prize_krw)}
        </span>
      </div>
    </div>
  );
}
