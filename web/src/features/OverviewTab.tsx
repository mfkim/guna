import { api, unwrap } from "@/api/client";
import { LottoBall } from "@/components/LottoBall";
import { Badge, ErrorBanner, LoadingBlock, SectionCard, StatCard } from "@/components/UiPrimitives";
import {
  ballZoneColor,
  formatCompactKrw,
  formatKrw,
  formatNumber,
  formatPValue,
  formatPct,
} from "@/lib/format";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ChevronLeft, ChevronRight, Database, Plus, RefreshCw } from "lucide-react";
import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const PAGE_SIZE = 10;

export function OverviewTab() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(0);

  const latestQuery = useQuery({
    queryKey: ["draws", "latest"],
    queryFn: async () => unwrap(await api.GET("/api/v1/draws/latest")),
  });

  const overviewQuery = useQuery({
    queryKey: ["analytics", "overview"],
    queryFn: async () => unwrap(await api.GET("/api/v1/analytics/overview")),
  });

  const drawsQuery = useQuery({
    queryKey: ["draws", "list", page],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/draws", {
          params: { query: { limit: PAGE_SIZE, offset: page * PAGE_SIZE } },
        }),
      ),
  });

  const refreshMutation = useMutation({
    mutationFn: async () => unwrap(await api.POST("/api/v1/analytics/snapshots/refresh")),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["analytics"] });
    },
  });

  if (latestQuery.isLoading || overviewQuery.isLoading) {
    return <LoadingBlock label="최신 회차 및 전체 무작위성 통계를 불러오는 중..." />;
  }

  if (latestQuery.isError) {
    return <ErrorBanner error={latestQuery.error} onRetry={() => latestQuery.refetch()} />;
  }

  if (overviewQuery.isError) {
    return <ErrorBanner error={overviewQuery.error} onRetry={() => overviewQuery.refetch()} />;
  }

  const latest = latestQuery.data;
  const overview = overviewQuery.data;

  if (!latest || !overview) {
    return null;
  }

  const { summary, randomness } = overview;
  const expectedFreq = (summary.rounds * 6) / 45;
  const freqData = Array.from({ length: 45 }, (_, idx) => {
    const num = idx + 1;
    return {
      num,
      count: summary.number_counts[String(num)] ?? 0,
      color: ballZoneColor(num),
    };
  });

  const totalDraws = drawsQuery.data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(totalDraws / PAGE_SIZE));

  return (
    <div className="space-y-6">
      {/* 최신 회차 히어로 */}
      <section className="rounded-2xl border border-slate-800/80 bg-gradient-to-br from-slate-900/90 via-slate-900/70 to-sky-950/30 p-6 shadow-xl">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="sky">최신 추첨 결과</Badge>
              <Badge tone={overview.cached ? "emerald" : "amber"}>
                <Database className="mr-1 h-3 w-3" />
                {overview.cached ? "Snapshot Cache Hit" : "Freshly Computed"} · R
                {overview.as_of_round}
              </Badge>
            </div>
            <h1 className="mt-3 text-2xl font-bold tracking-tight text-white">
              제 {formatNumber(latest.round)}회 당첨번호
            </h1>
            <p className="mt-1 font-mono text-xs text-slate-400">추첨일 {latest.drawn_on}</p>
          </div>

          <button
            type="button"
            onClick={() => refreshMutation.mutate()}
            disabled={refreshMutation.isPending}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-2 text-xs font-medium text-slate-200 transition hover:bg-slate-700 disabled:opacity-50"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${refreshMutation.isPending ? "animate-spin" : ""}`}
            />
            {refreshMutation.isPending ? "스냅샷 갱신 중..." : "스냅샷 재계산"}
          </button>
        </div>

        <div className="mt-6 flex flex-wrap items-center gap-2.5">
          {latest.numbers.map((n) => (
            <LottoBall key={n} number={n} size="lg" />
          ))}
          <Plus className="mx-1 h-5 w-5 text-slate-500" />
          <LottoBall number={latest.bonus} size="lg" isBonus />
        </div>

        <div className="mt-6 grid grid-cols-1 gap-3 border-t border-slate-800/70 pt-5 sm:grid-cols-3">
          <div className="rounded-xl bg-slate-950/50 px-4 py-3">
            <p className="text-xs text-slate-400">1등 당첨금 (1인당)</p>
            <p className="mt-1 font-mono text-lg font-bold text-amber-300 tabular-nums">
              {formatKrw(latest.first_prize_amount)}
            </p>
            <p className="mt-0.5 text-xs text-slate-400">
              당첨 {formatNumber(latest.first_winners)}명
              {latest.first_auto_winners !== null && latest.first_auto_winners !== undefined && (
                <>
                  {" "}
                  (자동 {latest.first_auto_winners} · 수동 {latest.first_manual_winners ?? 0} ·
                  반자동 {latest.first_semi_auto_winners ?? 0})
                </>
              )}
            </p>
          </div>

          <div className="rounded-xl bg-slate-950/50 px-4 py-3">
            <p className="text-xs text-slate-400">총 판매액</p>
            <p className="mt-1 font-mono text-lg font-bold text-white tabular-nums">
              {formatCompactKrw(latest.total_sales_amount)}
            </p>
            <p className="mt-0.5 font-mono text-xs text-slate-400 tabular-nums">
              {formatKrw(latest.total_sales_amount)}
            </p>
          </div>

          <div className="rounded-xl bg-slate-950/50 px-4 py-3">
            <p className="text-xs text-slate-400">2등 · 3등 당첨 현황</p>
            <p className="mt-1 font-mono text-sm font-semibold text-slate-200 tabular-nums">
              2등 {formatNumber(latest.second_winners)}명 (
              {formatCompactKrw(latest.second_prize_amount)})
            </p>
            <p className="mt-0.5 font-mono text-xs text-slate-400 tabular-nums">
              3등 {formatNumber(latest.third_winners)}명 (
              {formatCompactKrw(latest.third_prize_amount)})
            </p>
          </div>
        </div>
      </section>

      {/* Bento KPI Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="분석 대상 회차"
          value={`${formatNumber(summary.rounds)}회`}
          sub={`제 ${summary.first_round}회 ~ 제 ${summary.last_round}회`}
          tone="sky"
        />
        <StatCard
          label="6개 번호 합계 평균"
          value={summary.sum_mean.toFixed(1)}
          sub={`표준편차 ${summary.sum_std.toFixed(1)} · 100~175 구간 ${formatPct(summary.sum_in_100_175_pct)}`}
        />
        <StatCard
          label="고번호(32~45) 평균 출현"
          value={`${summary.above_31_mean.toFixed(2)}개`}
          sub={`2개 이상 포함 비율 ${formatPct(summary.above_31_ge_2_pct)}`}
        />
        <StatCard
          label="무작위성 가설검정 (Holm)"
          value={randomness.any_rejected ? "이상 탐지" : "귀무가설 유지"}
          sub={`6종 검정 · α = ${randomness.alpha}`}
          tone={randomness.any_rejected ? "amber" : "emerald"}
        />
      </div>

      {/* 1~45 출현 빈도 차트 */}
      <SectionCard
        title="번호별 누적 출현 빈도 (1~45)"
        subtitle={`이론 기댓값 ${expectedFreq.toFixed(1)}회 (점선) 대비 실측 분포 · 구간별 공식 로또 색상 적용`}
      >
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={freqData} margin={{ top: 10, right: 12, left: -12, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
              <XAxis
                dataKey="num"
                tick={{ fill: "#94a3b8", fontSize: 11 }}
                tickLine={false}
                axisLine={{ stroke: "#334155" }}
                interval={1}
              />
              <YAxis
                tick={{ fill: "#94a3b8", fontSize: 11 }}
                tickLine={false}
                axisLine={false}
                domain={["dataMin - 15", "dataMax + 10"]}
              />
              <Tooltip
                cursor={{ fill: "rgba(169,127,239,0.28)", stroke: "#c6a6ff" }}
                contentStyle={{
                  backgroundColor: "#17131f",
                  borderColor: "#70549e",
                  borderRadius: "0.85rem",
                  boxShadow: "0 14px 36px rgba(0,0,0,0.5)",
                  color: "#f5f0ff",
                  fontSize: "12px",
                }}
                labelStyle={{ color: "#faf7ff", fontWeight: 600 }}
                itemStyle={{ color: "#e4d7fa" }}
                formatter={(value) => [`${String(value)}회`, "누적 출현"]}
                labelFormatter={(label) => `번호 ${String(label)}`}
              />
              <ReferenceLine
                y={expectedFreq}
                stroke="#38bdf8"
                strokeDasharray="4 4"
                strokeWidth={1.5}
              />
              <Bar
                dataKey="count"
                radius={[4, 4, 0, 0]}
                activeBar={{ fill: "#c4a4ff", stroke: "#f7f0ff", strokeWidth: 2 }}
              >
                {freqData.map((entry) => (
                  <Cell key={entry.num} fill={entry.color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </SectionCard>

      {/* 6종 무작위성 검정 테이블 */}
      <SectionCard
        title="6종 통계적 무작위성 검정 (Holm-Bonferroni 보정)"
        subtitle={randomness.conclusion}
        action={
          <Badge tone={randomness.any_rejected ? "rose" : "emerald"}>
            <CheckCircle2 className="mr-1 h-3 w-3" />
            {randomness.any_rejected ? "기각 항목 있음" : "완전 무작위성과 일치"}
          </Badge>
        }
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="py-2.5 pr-4 font-medium">검정 항목</th>
                <th className="py-2.5 pr-4 font-medium">통계량</th>
                <th className="py-2.5 pr-4 font-medium text-right">Raw p-value</th>
                <th className="py-2.5 pr-4 font-medium text-right">Holm 보정 p</th>
                <th className="py-2.5 pr-4 font-medium text-center">판정</th>
                <th className="py-2.5 font-medium">세부 설명</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {randomness.tests.map((test) => (
                <tr key={test.name} className="hover:bg-slate-800/30">
                  <td className="py-3 pr-4 font-medium text-slate-100">{test.name}</td>
                  <td className="py-3 pr-4 font-mono text-slate-300 tabular-nums">
                    {test.statistic_name} = {test.statistic.toFixed(3)}
                  </td>
                  <td className="py-3 pr-4 text-right font-mono text-slate-300 tabular-nums">
                    {formatPValue(test.p_value)}
                  </td>
                  <td className="py-3 pr-4 text-right font-mono font-semibold text-white tabular-nums">
                    {formatPValue(test.adjusted_p_value)}
                  </td>
                  <td className="py-3 pr-4 text-center">
                    <Badge tone={test.reject_h0 ? "rose" : "emerald"}>
                      {test.reject_h0 ? "H0 기각" : "H0 유지"}
                    </Badge>
                  </td>
                  <td className="py-3 text-slate-400">{test.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>

      {/* 최근 회차 목록 (페이지네이션) */}
      <SectionCard
        title="최근 추첨 히스토리"
        subtitle={`총 ${formatNumber(totalDraws)}회차 기록`}
        action={
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setPage((p) => Math.max(0, p - 1))}
              disabled={page === 0}
              className="rounded-lg border border-slate-700 bg-slate-800 p-1.5 text-slate-300 hover:bg-slate-700 disabled:opacity-40"
              aria-label="이전 페이지"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <span className="font-mono text-xs text-slate-300 tabular-nums">
              {page + 1} / {totalPages}
            </span>
            <button
              type="button"
              onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
              disabled={page + 1 >= totalPages}
              className="rounded-lg border border-slate-700 bg-slate-800 p-1.5 text-slate-300 hover:bg-slate-700 disabled:opacity-40"
              aria-label="다음 페이지"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        }
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="py-2.5 pr-3 font-medium">회차</th>
                <th className="py-2.5 pr-3 font-medium">추첨일</th>
                <th className="py-2.5 pr-3 font-medium">당첨번호 (+보너스)</th>
                <th className="py-2.5 pr-3 font-medium text-right">1등 당첨자</th>
                <th className="py-2.5 font-medium text-right">1등 당첨금</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {(drawsQuery.data?.items ?? []).map((row) => (
                <tr key={row.round} className="hover:bg-slate-800/30">
                  <td className="py-2.5 pr-3 font-mono font-semibold text-white tabular-nums">
                    {row.round}회
                  </td>
                  <td className="py-2.5 pr-3 font-mono text-slate-400 tabular-nums">
                    {row.drawn_on}
                  </td>
                  <td className="py-2.5 pr-3">
                    <div className="flex items-center gap-1.5">
                      {row.numbers.map((n) => (
                        <LottoBall key={n} number={n} size="sm" />
                      ))}
                      <span className="px-0.5 text-slate-500">+</span>
                      <LottoBall number={row.bonus} size="sm" isBonus />
                    </div>
                  </td>
                  <td className="py-2.5 pr-3 text-right font-mono text-slate-200 tabular-nums">
                    {formatNumber(row.first_winners)}명
                  </td>
                  <td className="py-2.5 text-right font-mono text-amber-300 tabular-nums">
                    {formatCompactKrw(row.first_prize_amount)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>
    </div>
  );
}
