import { ApiProblemError } from "@/api/client";
import { clsx } from "clsx";
import { AlertTriangle, RefreshCw } from "lucide-react";
import type { ReactNode } from "react";

export function SectionCard({
  title,
  subtitle,
  action,
  children,
  className,
}: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={clsx("guna-card p-4 sm:p-5", className)}>
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--border-default)] pb-3.5">
        <div>
          <h2 className="text-[15px] font-bold tracking-tight text-[var(--text-primary)]">
            {title}
          </h2>
          {subtitle && <p className="mt-0.5 text-xs text-[var(--text-secondary)]">{subtitle}</p>}
        </div>
        {action && <div className="shrink-0">{action}</div>}
      </div>
      <div className="mt-4">{children}</div>
    </section>
  );
}

export function StatCard({
  label,
  value,
  sub,
  tone = "default",
}: {
  label: string;
  value: string;
  sub?: string;
  tone?: "default" | "emerald" | "sky" | "amber" | "rose";
}) {
  const toneClass = {
    default: "border-[var(--border-default)] bg-[var(--bg-surface)]",
    emerald: "border-emerald-500/25 bg-[var(--success-soft)]",
    sky: "border-sky-500/25 bg-[var(--brand-soft)]",
    amber: "border-amber-500/25 bg-[var(--warning-soft)]",
    rose: "border-rose-500/25 bg-[var(--danger-soft)]",
  }[tone];

  return (
    <div className={clsx("rounded-2xl border p-4 shadow-[var(--card-shadow)]", toneClass)}>
      <p className="text-xs font-medium text-[var(--text-secondary)]">{label}</p>
      <p className="mt-1.5 font-mono text-xl font-bold tracking-tight text-[var(--text-primary)] tabular-nums sm:text-2xl">
        {value}
      </p>
      {sub && <p className="mt-1 text-xs text-[var(--text-muted)]">{sub}</p>}
    </div>
  );
}

export function ErrorBanner({
  error,
  onRetry,
}: {
  error: unknown;
  onRetry?: () => void;
}) {
  const title =
    error instanceof ApiProblemError ? `${error.title} (${error.status})` : "데이터 로드 실패";
  const detail =
    error instanceof ApiProblemError
      ? error.detail
      : error instanceof Error
        ? error.message
        : "백엔드 API 응답을 확인해 주세요.";

  return (
    <div
      role="alert"
      className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-rose-500/30 bg-[var(--danger-soft)] px-4 py-3 text-sm text-rose-700 dark:text-rose-200"
    >
      <div className="flex items-start gap-2.5">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-500" aria-hidden="true" />
        <div>
          <p className="font-semibold">{title}</p>
          <p className="mt-0.5 text-xs opacity-90">{detail}</p>
        </div>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/35 bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-semibold text-rose-600 hover:bg-rose-500/10 dark:text-rose-200"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          다시 시도
        </button>
      )}
    </div>
  );
}

export function LoadingBlock({ label = "데이터를 불러오는 중..." }: { label?: string }) {
  return (
    <div className="guna-card flex items-center justify-center gap-3 py-14 text-sm text-[var(--text-secondary)]">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-[var(--border-strong)] border-t-[var(--brand)]" />
      <span>{label}</span>
    </div>
  );
}

export function Badge({
  children,
  tone = "slate",
}: {
  children: ReactNode;
  tone?: "slate" | "emerald" | "sky" | "amber" | "rose";
}) {
  const styles = {
    slate: "border-[var(--border-strong)] bg-[var(--bg-subtle)] text-[var(--text-secondary)]",
    emerald:
      "border-emerald-500/30 bg-[var(--success-soft)] text-emerald-700 dark:text-emerald-300",
    sky: "border-sky-500/30 bg-[var(--brand-soft)] text-[#1B64DA] dark:text-sky-300",
    amber: "border-amber-500/30 bg-[var(--warning-soft)] text-amber-700 dark:text-amber-300",
    rose: "border-rose-500/30 bg-[var(--danger-soft)] text-rose-700 dark:text-rose-300",
  }[tone];

  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tabular-nums",
        styles,
      )}
    >
      {children}
    </span>
  );
}
