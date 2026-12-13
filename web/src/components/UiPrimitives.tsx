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
    <section
      className={clsx(
        "rounded-2xl border border-slate-800/80 bg-slate-900/55 p-5 shadow-xl shadow-black/20",
        className,
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800/70 pb-4">
        <div>
          <h2 className="text-base font-semibold tracking-tight text-white">{title}</h2>
          {subtitle && <p className="mt-1 text-xs text-slate-400">{subtitle}</p>}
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
  const toneRing = {
    default: "border-slate-800/80",
    emerald: "border-emerald-500/30 bg-emerald-950/15",
    sky: "border-sky-500/30 bg-sky-950/15",
    amber: "border-amber-500/30 bg-amber-950/15",
    rose: "border-rose-500/30 bg-rose-950/15",
  }[tone];

  return (
    <div className={clsx("rounded-xl border bg-slate-900/60 p-4", toneRing)}>
      <p className="text-xs font-medium text-slate-400">{label}</p>
      <p className="mt-2 font-mono text-2xl font-bold tracking-tight text-white tabular-nums">
        {value}
      </p>
      {sub && <p className="mt-1.5 text-xs text-slate-400">{sub}</p>}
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
      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-500/40 bg-rose-950/30 px-4 py-3 text-sm text-rose-200"
    >
      <div className="flex items-start gap-2.5">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
        <div>
          <p className="font-semibold text-rose-100">{title}</p>
          <p className="mt-0.5 text-xs text-rose-200/85">{detail}</p>
        </div>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 rounded-lg border border-rose-400/40 bg-rose-500/15 px-3 py-1.5 text-xs font-medium text-rose-100 hover:bg-rose-500/25"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          다시 시도
        </button>
      )}
    </div>
  );
}

export function LoadingBlock({ label = "데이터를 불러오는 중..." }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-3 rounded-2xl border border-slate-800/70 bg-slate-900/40 py-14 text-sm text-slate-400">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-700 border-t-sky-400" />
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
    slate: "border-slate-700 bg-slate-800/80 text-slate-300",
    emerald: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
    sky: "border-sky-500/40 bg-sky-500/15 text-sky-300",
    amber: "border-amber-500/40 bg-amber-500/15 text-amber-300",
    rose: "border-rose-500/40 bg-rose-500/15 text-rose-300",
  }[tone];

  return (
    <span
      className={clsx(
        "inline-flex items-center rounded-md border px-2 py-0.5 font-mono text-[11px] font-medium tabular-nums",
        styles,
      )}
    >
      {children}
    </span>
  );
}
