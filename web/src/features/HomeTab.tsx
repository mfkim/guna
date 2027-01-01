import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  CheckCircle2,
  Clock,
  Dices,
  QrCode,
  User,
  Wallet,
  XCircle,
} from "lucide-react";
import { useEffect, useState } from "react";
import { api, unwrap } from "@/api/client";
import type { components } from "@/api/schema";
import { LottoBall } from "@/components/LottoBall";
import { useAuth } from "@/lib/auth";
import { formatCompactKrw, formatCountdown, formatDateKr } from "@/lib/format";
import { loadLocalLedger, subscribeLocalLedger, summarizeLocalLedger } from "@/lib/localLedger";

type LatestDrawPayload = components["schemas"]["LatestDrawResponse"];

interface HomeTabProps {
  latestDraw: LatestDrawPayload | undefined;
  pgVersion: string | undefined;
  readySuccess: boolean;
  readyError: boolean;
  onOpenScan: () => void;
  onOpenLedger: () => void;
  onOpenPick: () => void;
}

export function HomeTab({
  latestDraw,
  pgVersion,
  readySuccess,
  readyError,
  onOpenScan,
  onOpenLedger,
  onOpenPick,
}: HomeTabProps) {
  const { user, openAuthSheet } = useAuth();
  const [nowMs, setNowMs] = useState(() => Date.now());
  const [localEntries, setLocalEntries] = useState(() => loadLocalLedger());

  useEffect(() => {
    const id = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, []);

  useEffect(() => {
    return subscribeLocalLedger(() => setLocalEntries(loadLocalLedger()));
  }, []);

  const summaryQuery = useQuery({
    queryKey: ["ledger", "summary", user?.id],
    enabled: Boolean(user),
    queryFn: async () => unwrap(await api.GET("/api/v1/ledger/summary")),
  });

  const summary = user ? summaryQuery.data : summarizeLocalLedger(localEntries);
  const draw = latestDraw?.latest ?? null;

  return (
    <div className="space-y-4">
      {/* Hero & countdown */}
      <section className="guna-card space-y-3 p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-xs font-bold text-[var(--brand)]">
            {user ? `${user.nickname}님, 반가워요` : "찍으면 기록되는 로또 가계부"}
          </p>
          {latestDraw && (
            <span className="inline-flex items-center gap-1 rounded-full bg-[var(--brand-soft)] px-2.5 py-1 text-[11px] font-extrabold text-[var(--brand)] tabular-nums">
              <Clock className="h-3 w-3" aria-hidden="true" />제 {latestDraw.next_round}회{" "}
              {formatCountdown(latestDraw.next_draw_at, nowMs)}
            </span>
          )}
        </div>

        <h1 className="text-2xl font-extrabold leading-snug tracking-tight sm:text-3xl">
          이번 주 번호는
          <br className="sm:hidden" /> 이거구나.
        </h1>

        <div className="flex flex-wrap gap-2 pt-1">
          <button
            type="button"
            onClick={onOpenScan}
            className="inline-flex min-h-[46px] flex-1 items-center justify-center gap-2 rounded-2xl bg-[var(--brand)] px-4 text-sm font-extrabold text-white sm:flex-none"
          >
            <QrCode className="h-4 w-4" aria-hidden="true" />
            QR 바로 확인
          </button>
          <button
            type="button"
            onClick={onOpenPick}
            className="inline-flex min-h-[46px] flex-1 items-center justify-center gap-2 rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-surface)] px-4 text-sm font-bold text-[var(--text-primary)] sm:flex-none"
          >
            <Dices className="h-4 w-4" aria-hidden="true" />
            번호 뽑고 저장
          </button>
          {!user && (
            <button
              type="button"
              onClick={() => openAuthSheet("가입 30초 만에 나만의 가계부를 백업해 보세요.")}
              className="inline-flex min-h-[46px] items-center justify-center gap-1.5 rounded-2xl bg-[var(--bg-subtle)] px-4 text-sm font-bold text-[var(--text-secondary)]"
            >
              <User className="h-4 w-4" aria-hidden="true" />
              로그인
            </button>
          )}
        </div>
      </section>

      {/* Latest official draw */}
      {draw && (
        <section className="guna-card space-y-3 p-5">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-[11px] font-bold text-[var(--text-muted)]">최신 공식 당첨번호</p>
              <h2 className="text-base font-extrabold">
                제 {draw.round}회{" "}
                <span className="ml-1 text-xs font-medium text-[var(--text-secondary)]">
                  {formatDateKr(draw.drawn_on)}
                </span>
              </h2>
            </div>
            {draw.first_winners !== null && (
              <span className="rounded-full bg-[var(--bg-subtle)] px-2.5 py-1 text-[11px] font-bold text-[var(--text-secondary)]">
                1등 {draw.first_winners}명
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {draw.numbers.map((num) => (
              <LottoBall key={num} number={num} size="lg" />
            ))}
            <span className="px-0.5 text-sm font-black text-[var(--text-muted)]">+</span>
            <LottoBall number={draw.bonus} size="lg" bonus />
          </div>

          {draw.first_prize_amount !== null && (
            <div className="grid grid-cols-2 gap-2 pt-1">
              <div className="rounded-xl bg-[var(--bg-subtle)] p-3">
                <p className="text-[11px] text-[var(--text-muted)]">1등 당첨금 (세전)</p>
                <p className="mt-0.5 text-sm font-extrabold tabular-nums">
                  {formatCompactKrw(draw.first_prize_amount)}
                </p>
              </div>
              <div className="rounded-xl bg-[var(--bg-subtle)] p-3">
                <p className="text-[11px] text-[var(--text-muted)]">세후 실수령 추정</p>
                <p className="mt-0.5 text-sm font-extrabold text-[var(--brand)] tabular-nums">
                  {formatCompactKrw(draw.first_prize_net_amount ?? draw.first_prize_amount)}
                </p>
              </div>
            </div>
          )}
        </section>
      )}

      {/* Ledger snapshot */}
      <button
        type="button"
        onClick={onOpenLedger}
        className="guna-card flex w-full flex-col gap-3 p-5 text-left"
      >
        <div className="flex w-full items-center justify-between">
          <span className="inline-flex items-center gap-2 text-sm font-extrabold">
            <Wallet className="h-4 w-4 text-[var(--brand)]" aria-hidden="true" />내 가계부 요약
          </span>
          <ArrowRight className="h-4 w-4 text-[var(--text-muted)]" aria-hidden="true" />
        </div>
        <div className="grid w-full grid-cols-3 gap-2">
          <div className="rounded-xl bg-[var(--bg-subtle)] p-2.5">
            <p className="text-[11px] text-[var(--text-muted)]">구매액</p>
            <p className="mt-0.5 text-sm font-extrabold tabular-nums">
              {formatCompactKrw(summary?.total_cost_krw ?? 0)}
            </p>
          </div>
          <div className="rounded-xl bg-[var(--bg-subtle)] p-2.5">
            <p className="text-[11px] text-[var(--text-muted)]">당첨금</p>
            <p className="mt-0.5 text-sm font-extrabold text-[var(--success)] tabular-nums">
              {formatCompactKrw(summary?.total_net_prize_krw ?? 0)}
            </p>
          </div>
          <div className="rounded-xl bg-[var(--bg-subtle)] p-2.5">
            <p className="text-[11px] text-[var(--text-muted)]">관심 번호</p>
            <p className="mt-0.5 text-sm font-extrabold tabular-nums">
              {summary?.watch_entries ?? 0}건
            </p>
          </div>
        </div>
      </button>

      {/* Compact server health chip */}
      <div className="flex items-center justify-between rounded-2xl border border-[var(--border-default)] bg-[var(--bg-surface)] px-4 py-2.5 text-xs">
        <span className="font-bold text-[var(--text-secondary)]">
          {pgVersion ? `PostgreSQL ${pgVersion}` : "데이터베이스 확인 중..."}
          {latestDraw && latestDraw.total_rounds > 0
            ? ` · 공식 ${latestDraw.total_rounds.toLocaleString("ko-KR")}회차`
            : ""}
        </span>
        {readySuccess ? (
          <span className="inline-flex items-center gap-1 font-bold text-[var(--success)]">
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            연결됨
          </span>
        ) : readyError ? (
          <span className="inline-flex items-center gap-1 font-bold text-[var(--danger)]">
            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
            연결 실패
          </span>
        ) : null}
      </div>
    </div>
  );
}
