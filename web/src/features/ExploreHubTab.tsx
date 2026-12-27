import { api, unwrap } from "@/api/client";
import { AdSlot } from "@/components/AdSlot";
import { LottoBall } from "@/components/LottoBall";
import { TimeMachineShareCard } from "@/components/TimeMachineShareCard";
import { Badge, ErrorBanner, LoadingBlock } from "@/components/UiPrimitives";
import { formatCompactKrw, formatKrw } from "@/lib/format";
import { useMutation } from "@tanstack/react-query";
import { clsx } from "clsx";
import { Compass, Dices, FlaskConical, History, MapPin, Navigation, Share2 } from "lucide-react";
import { Suspense, lazy, useState } from "react";

const OverviewTab = lazy(() => import("./OverviewTab").then((m) => ({ default: m.OverviewTab })));
const BacktestTab = lazy(() => import("./BacktestTab").then((m) => ({ default: m.BacktestTab })));
const RetailersTab = lazy(() =>
  import("./RetailersTab").then((m) => ({ default: m.RetailersTab })),
);
const NearbyRetailersPanel = lazy(() =>
  import("./NearbyRetailersPanel").then((m) => ({ default: m.NearbyRetailersPanel })),
);

type SubTab = "timemachine" | "nearby" | "overview" | "backtest" | "retailers";

function randomSixSorted(): number[] {
  const pool = Array.from({ length: 45 }, (_, i) => i + 1);
  for (let i = pool.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    const tmp = pool[i] ?? 1;
    pool[i] = pool[j] ?? 1;
    pool[j] = tmp;
  }
  return pool.slice(0, 6).sort((a, b) => a - b);
}

export function ExploreHubTab({ initialSub = "timemachine" }: { initialSub?: SubTab }) {
  const [sub, setSub] = useState<SubTab>(initialSub);

  return (
    <div className="space-y-4">
      <div className="guna-card flex gap-1 overflow-x-auto p-1.5 no-scrollbar">
        {(
          [
            { id: "timemachine", label: "타임머신", icon: History },
            { id: "nearby", label: "내 주변 명당", icon: Navigation },
            { id: "overview", label: "회차·통계", icon: Compass },
            { id: "backtest", label: "백테스트", icon: FlaskConical },
            { id: "retailers", label: "전국 지도", icon: MapPin },
          ] as const
        ).map((item) => {
          const Icon = item.icon;
          const active = sub === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setSub(item.id)}
              className={clsx(
                "flex h-10 flex-1 shrink-0 items-center justify-center gap-1.5 rounded-xl px-3 text-xs font-bold whitespace-nowrap transition-colors sm:text-sm",
                active
                  ? "bg-[var(--brand)] text-white shadow-xs"
                  : "text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]",
              )}
            >
              <Icon className="h-4 w-4" aria-hidden="true" />
              <span>{item.label}</span>
            </button>
          );
        })}
      </div>

      {sub === "timemachine" && <TimeMachinePanel />}
      {sub === "nearby" && (
        <Suspense fallback={<LoadingBlock label="내 주변 명당 레이더를 불러오는 중..." />}>
          <NearbyRetailersPanel />
        </Suspense>
      )}
      {sub === "overview" && (
        <div className="guna-legacy-panel">
          <Suspense fallback={<LoadingBlock label="회차 통계를 불러오는 중..." />}>
            <OverviewTab />
          </Suspense>
        </div>
      )}
      {sub === "backtest" && (
        <div className="guna-legacy-panel">
          <Suspense fallback={<LoadingBlock label="백테스트를 불러오는 중..." />}>
            <BacktestTab />
          </Suspense>
        </div>
      )}
      {sub === "retailers" && (
        <div className="guna-legacy-panel">
          <Suspense fallback={<LoadingBlock label="명당 지도를 불러오는 중..." />}>
            <RetailersTab />
          </Suspense>
        </div>
      )}
    </div>
  );
}

function TimeMachinePanel() {
  const [numbers, setNumbers] = useState<number[]>([3, 12, 19, 27, 34, 42]);
  const [shareOpen, setShareOpen] = useState(false);

  const simMutation = useMutation({
    mutationFn: async () =>
      unwrap(await api.POST("/api/v1/analytics/timemachine", { body: { numbers } })),
  });

  function toggleNum(num: number) {
    setNumbers((prev) => {
      if (prev.includes(num)) return prev.filter((n) => n !== num);
      if (prev.length >= 6) return prev;
      return [...prev, num].sort((a, b) => a - b);
    });
  }

  return (
    <div className="space-y-4">
      <section className="guna-card space-y-4 p-4 sm:p-5">
        <div>
          <h2 className="text-base font-extrabold text-[var(--text-primary)]">내 번호 타임머신</h2>
          <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
            이 6개 번호를 1회부터 매주 샀다면 총 얼마를 쓰고 얼마나 돌려받았을까요?
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {numbers.map((n) => (
            <LottoBall key={n} number={n} size="md" />
          ))}
          {numbers.length < 6 && (
            <span className="text-xs font-medium text-[var(--text-muted)]">
              {6 - numbers.length}개 더 선택해 주세요
            </span>
          )}
        </div>

        <div className="grid grid-cols-9 gap-1.5 sm:gap-2">
          {Array.from({ length: 45 }, (_, i) => i + 1).map((num) => {
            const selected = numbers.includes(num);
            return (
              <button
                key={num}
                type="button"
                onClick={() => toggleNum(num)}
                className={clsx(
                  "flex h-9 items-center justify-center rounded-xl font-mono text-xs font-bold tabular-nums transition-all active:scale-95",
                  selected
                    ? "bg-[var(--brand)] text-white shadow-sm"
                    : "bg-[var(--bg-subtle)] text-[var(--text-primary)] hover:bg-[var(--bg-hover)]",
                )}
              >
                {num}
              </button>
            );
          })}
        </div>

        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setNumbers(randomSixSorted())}
            className="guna-btn-secondary h-11 px-4 text-xs"
          >
            <Dices className="h-4 w-4" aria-hidden="true" />
            랜덤
          </button>
          <button
            type="button"
            disabled={numbers.length !== 6 || simMutation.isPending}
            onClick={() => simMutation.mutate()}
            className="guna-btn-primary h-11 flex-1 text-sm"
          >
            <History className="h-4 w-4" aria-hidden="true" />
            {simMutation.isPending ? "타임머신 가동 중..." : "역대 전 회차 돌려보기"}
          </button>
        </div>
      </section>

      {simMutation.isError && <ErrorBanner error={simMutation.error} />}

      {simMutation.data && (
        <section className="guna-card space-y-4 p-4 sm:p-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <Badge tone="sky">
                {simMutation.data.first_round}~{simMutation.data.last_round}회 (
                {simMutation.data.rounds_simulated}회)
              </Badge>
              <h3 className="mt-2 text-lg font-extrabold leading-snug text-[var(--text-primary)]">
                {simMutation.data.share_headline}
              </h3>
            </div>
            <button
              type="button"
              onClick={() => setShareOpen(true)}
              className="guna-btn-primary h-9 px-3.5 text-xs"
            >
              <Share2 className="h-3.5 w-3.5" aria-hidden="true" />
              이미지 카드 공유
            </button>
          </div>

          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            <div className="guna-subtle p-3">
              <p className="text-[11px] text-[var(--text-muted)]">총 구매액</p>
              <p className="mt-1 font-mono text-sm font-bold text-[var(--text-primary)] tabular-nums">
                {formatCompactKrw(simMutation.data.total_spent_krw)}
              </p>
            </div>
            <div className="guna-subtle p-3">
              <p className="text-[11px] text-[var(--text-muted)]">세후 당첨금</p>
              <p className="mt-1 font-mono text-sm font-bold text-emerald-600 dark:text-emerald-400 tabular-nums">
                {formatCompactKrw(simMutation.data.total_net_prize_krw)}
              </p>
            </div>
            <div className="guna-subtle p-3">
              <p className="text-[11px] text-[var(--text-muted)]">수익률</p>
              <p className="mt-1 font-mono text-sm font-bold text-[var(--text-primary)] tabular-nums">
                {simMutation.data.roi_pct > 0
                  ? `+${simMutation.data.roi_pct.toFixed(1)}%`
                  : `${simMutation.data.roi_pct.toFixed(1)}%`}
              </p>
            </div>
            <div className="guna-subtle p-3">
              <p className="text-[11px] text-[var(--text-muted)]">독식 지수</p>
              <p className="mt-1 font-mono text-sm font-bold text-[var(--brand)] tabular-nums">
                {simMutation.data.predicted_crowding_ratio.toFixed(2)}x
              </p>
            </div>
          </div>

          <div className="grid grid-cols-5 gap-2">
            {[1, 2, 3, 4, 5].map((rank) => {
              const cnt = simMutation.data.rank_counts[String(rank)] ?? 0;
              return (
                <div key={rank} className="guna-subtle px-2 py-2.5 text-center">
                  <p className="text-[11px] text-[var(--text-muted)]">{rank}등</p>
                  <p className="mt-0.5 font-mono text-sm font-bold text-[var(--text-primary)] tabular-nums">
                    {cnt}회
                  </p>
                </div>
              );
            })}
          </div>

          {simMutation.data.top_hits.length > 0 && (
            <div className="space-y-2 border-t border-[var(--border-default)] pt-3">
              <p className="text-xs font-bold text-[var(--text-secondary)]">주요 당첨 이력</p>
              {simMutation.data.top_hits.slice(0, 5).map((hit) => (
                <div
                  key={`${hit.round}-${hit.rank}`}
                  className="guna-subtle flex items-center justify-between gap-2 px-3 py-2 text-xs"
                >
                  <span className="font-mono font-bold text-[var(--text-primary)] tabular-nums">
                    {hit.round}회 · {hit.rank}등
                  </span>
                  <span className="font-mono font-bold text-emerald-600 dark:text-emerald-400 tabular-nums">
                    {formatKrw(hit.net_prize_krw)}
                  </span>
                </div>
              ))}
            </div>
          )}
          <AdSlot placement="timemachine_result" />
        </section>
      )}

      {simMutation.data && (
        <TimeMachineShareCard
          data={simMutation.data}
          open={shareOpen}
          onClose={() => setShareOpen(false)}
        />
      )}
    </div>
  );
}
