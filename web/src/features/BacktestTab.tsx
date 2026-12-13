import { api, unwrap } from "@/api/client";
import { Badge, ErrorBanner, LoadingBlock, SectionCard, StatCard } from "@/components/UiPrimitives";
import { STRATEGY_LABELS, formatNumber, formatPValue, formatPct } from "@/lib/format";
import { useQuery } from "@tanstack/react-query";
import { FlaskConical, Play, RotateCcw } from "lucide-react";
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

const DEFAULT_PARAMS = {
  warmup: 100,
  games_per_round: 5,
  permutations: 1000,
  seed: 42,
};

export function BacktestTab() {
  const [form, setForm] = useState(DEFAULT_PARAMS);
  const [applied, setApplied] = useState(DEFAULT_PARAMS);

  const btQuery = useQuery({
    queryKey: ["analytics", "backtest", applied],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/analytics/backtest", {
          params: { query: applied },
        }),
      ),
  });

  const resetDefaults = () => {
    setForm(DEFAULT_PARAMS);
    setApplied(DEFAULT_PARAMS);
  };

  const data = btQuery.data;
  const chartData = (data?.backtest.results ?? []).map((r) => ({
    name: STRATEGY_LABELS[r.name] ?? r.name,
    rawName: r.name,
    diff: r.diff_vs_random,
    isBaseline: r.is_baseline,
    significant: r.significant_diff,
  }));

  return (
    <div className="space-y-6">
      <SectionCard
        title="워크포워드 백테스트 설정"
        subtitle="미래 정보 누수 없이 각 회차 직전까지의 과거 데이터로만 전략을 평가하고, 순열 검정 + Holm 보정으로 랜덤 대비 유의차를 검증합니다."
      >
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-6">
          <div>
            <label htmlFor="bt-warmup" className="block text-xs text-slate-400">
              워밍업 회차
            </label>
            <input
              id="bt-warmup"
              type="number"
              min={10}
              value={form.warmup}
              onChange={(e) => setForm((f) => ({ ...f, warmup: Number(e.target.value) || 100 }))}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-sm text-white"
            />
          </div>
          <div>
            <label htmlFor="bt-games" className="block text-xs text-slate-400">
              회차당 게임 수
            </label>
            <input
              id="bt-games"
              type="number"
              min={1}
              max={20}
              value={form.games_per_round}
              onChange={(e) =>
                setForm((f) => ({ ...f, games_per_round: Number(e.target.value) || 5 }))
              }
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-sm text-white"
            />
          </div>
          <div>
            <label htmlFor="bt-perm" className="block text-xs text-slate-400">
              순열 횟수
            </label>
            <input
              id="bt-perm"
              type="number"
              min={50}
              max={5000}
              step={50}
              value={form.permutations}
              onChange={(e) =>
                setForm((f) => ({ ...f, permutations: Number(e.target.value) || 1000 }))
              }
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-sm text-white"
            />
          </div>
          <div>
            <label htmlFor="bt-seed" className="block text-xs text-slate-400">
              시드
            </label>
            <input
              id="bt-seed"
              type="number"
              value={form.seed}
              onChange={(e) => setForm((f) => ({ ...f, seed: Number(e.target.value) || 42 }))}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-sm text-white"
            />
          </div>
          <div className="flex items-end">
            <button
              type="button"
              onClick={() => setApplied({ ...form })}
              disabled={btQuery.isFetching}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-sky-500 px-3 py-2 text-xs font-semibold text-white hover:bg-sky-400 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              실행
            </button>
          </div>
          <div className="flex items-end">
            <button
              type="button"
              onClick={resetDefaults}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-700"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              기본 캐시
            </button>
          </div>
        </div>
      </SectionCard>

      {btQuery.isLoading && <LoadingBlock label="워크포워드 백테스트 시뮬레이션 실행 중..." />}
      {btQuery.isError && <ErrorBanner error={btQuery.error} onRetry={() => btQuery.refetch()} />}

      {data && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label="평가 회차 구간"
              value={`${formatNumber(data.backtest.rounds_evaluated)}회`}
              sub={`제 ${data.backtest.first_eval_round}회 ~ 제 ${data.backtest.last_eval_round}회`}
              tone="sky"
            />
            <StatCard
              label="전략당 총 시뮬레이션"
              value={`${formatNumber(data.backtest.total_games_per_strategy)}게임`}
              sub={`회차당 ${data.backtest.games_per_round}게임 · 순열 ${formatNumber(data.backtest.n_permutations)}회`}
            />
            <StatCard
              label="랜덤 초과 수익 전략"
              value={data.backtest.any_significant ? "유의차 발견" : "0개 (우위 없음)"}
              sub={`Holm 보정 α = ${data.backtest.alpha}`}
              tone={data.backtest.any_significant ? "amber" : "emerald"}
            />
            <StatCard
              label="응답 소스"
              value={data.cached ? "Snapshot Cache" : "On-Demand"}
              sub={`기준 회차 R${data.as_of_round}`}
            />
          </div>

          <SectionCard
            title="랜덤 베이스라인 대비 평균 적중 번호 차이 (Δ Matches / Game)"
            subtitle={data.backtest.conclusion}
            action={
              <Badge tone="sky">
                <FlaskConical className="mr-1 h-3 w-3" />
                이론 기댓값 0.800개/게임
              </Badge>
            }
          >
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 10, right: 20, left: 4, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                  <XAxis
                    dataKey="name"
                    tick={{ fill: "#cbd5e1", fontSize: 11 }}
                    axisLine={{ stroke: "#334155" }}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fill: "#94a3b8", fontSize: 11 }}
                    axisLine={false}
                    tickLine={false}
                    tickFormatter={(v: number) => `${v >= 0 ? "+" : ""}${v.toFixed(3)}`}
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
                    formatter={(value) => [
                      `${Number(value) >= 0 ? "+" : ""}${Number(value).toFixed(4)}개`,
                      "랜덤 대비 Δ",
                    ]}
                  />
                  <ReferenceLine y={0} stroke="#64748b" />
                  <Bar
                    dataKey="diff"
                    radius={[6, 6, 0, 0]}
                    activeBar={{ fill: "#c4a4ff", stroke: "#f7f0ff", strokeWidth: 2 }}
                  >
                    {chartData.map((row) => (
                      <Cell
                        key={row.rawName}
                        fill={
                          row.isBaseline
                            ? "#64748b"
                            : row.significant
                              ? "#f59e0b"
                              : row.diff >= 0
                                ? "#38bdf8"
                                : "#f43f5e"
                        }
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </SectionCard>

          <SectionCard
            title="전략별 성과 비교표"
            subtitle="전 기간 누적 당첨 등수 분포 및 순열 검정 결과"
          >
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    <th className="py-2.5 pr-3 font-medium">전략</th>
                    <th className="py-2.5 pr-3 font-medium text-right">게임당 평균 적중</th>
                    <th className="py-2.5 pr-3 font-medium text-right">Δ vs 랜덤</th>
                    <th className="py-2.5 pr-3 font-medium text-right">Holm p-value</th>
                    <th className="py-2.5 pr-3 font-medium text-center">유의차</th>
                    <th className="py-2.5 pr-3 font-medium text-right">당첨률 (1~5등)</th>
                    <th className="py-2.5 font-medium text-right">1·2·3·4·5등</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {data.backtest.results.map((r) => (
                    <tr key={r.name} className="hover:bg-slate-800/30">
                      <td className="py-3 pr-3 font-medium text-white">
                        {STRATEGY_LABELS[r.name] ?? r.name}
                      </td>
                      <td className="py-3 pr-3 text-right font-mono text-slate-200 tabular-nums">
                        {r.mean_matches_per_game.toFixed(4)}
                      </td>
                      <td className="py-3 pr-3 text-right font-mono tabular-nums">
                        <span
                          className={
                            r.diff_vs_random > 0
                              ? "text-sky-300"
                              : r.diff_vs_random < 0
                                ? "text-rose-300"
                                : "text-slate-400"
                          }
                        >
                          {r.diff_vs_random >= 0 ? "+" : ""}
                          {r.diff_vs_random.toFixed(4)}
                        </span>
                      </td>
                      <td className="py-3 pr-3 text-right font-mono text-slate-300 tabular-nums">
                        {r.is_baseline ? "—" : formatPValue(r.adjusted_p_value)}
                      </td>
                      <td className="py-3 pr-3 text-center">
                        {r.is_baseline ? (
                          <Badge tone="slate">기준선</Badge>
                        ) : (
                          <Badge tone={r.significant_diff ? "amber" : "emerald"}>
                            {r.significant_diff ? "유의함" : "유의차 없음"}
                          </Badge>
                        )}
                      </td>
                      <td className="py-3 pr-3 text-right font-mono text-slate-200 tabular-nums">
                        {formatPct(r.prize_hit_rate_pct, 2)}
                      </td>
                      <td className="py-3 text-right font-mono text-slate-400 tabular-nums">
                        {[1, 2, 3, 4, 5]
                          .map((rank) => r.rank_counts[String(rank)] ?? 0)
                          .join(" / ")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </SectionCard>
        </>
      )}
    </div>
  );
}
