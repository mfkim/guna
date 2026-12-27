import { api, unwrap } from "@/api/client";
import { LottoBall } from "@/components/LottoBall";
import { OmrSlipView } from "@/components/OmrSlipView";
import { Badge, ErrorBanner, LoadingBlock, SectionCard } from "@/components/UiPrimitives";
import { FEATURE_WEIGHT_LABELS, formatNumber } from "@/lib/format";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookmarkPlus, Check, Dices, Info, LayoutGrid, ShieldAlert, Sparkles } from "lucide-react";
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

const GAME_LABELS = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"];

export function RecommendTab({
  latestRound,
  onNavigateToLedger,
}: {
  latestRound: number | null;
  onNavigateToLedger: () => void;
}) {
  const queryClient = useQueryClient();
  const [nGames, setNGames] = useState(5);
  const [poolSize, setPoolSize] = useState(2000);
  const [seed, setSeed] = useState(42);
  const [submitted, setSubmitted] = useState({ n_games: 5, pool_size: 2000, seed: 42 });

  const defaultTargetRound = (latestRound ?? 1254) + 1;
  const [targetRound, setTargetRound] = useState(defaultTargetRound);
  const [label, setLabel] = useState(`anti-crowding-r${defaultTargetRound}-s42`);
  const [registeredId, setRegisteredId] = useState<number | null>(null);
  const [omrOpen, setOmrOpen] = useState(false);

  const recQuery = useQuery({
    queryKey: ["recommendations", submitted],
    queryFn: async () =>
      unwrap(
        await api.POST("/api/v1/recommendations/generate", {
          body: submitted,
        }),
      ),
  });

  const registerMutation = useMutation({
    mutationFn: async () => {
      if (!recQuery.data) {
        throw new Error("추천 결과가 아직 생성되지 않았습니다.");
      }
      return unwrap(
        await api.POST("/api/v1/predictions", {
          body: {
            round: targetRound,
            label: label.trim(),
            strategy: recQuery.data.strategy,
            games: recQuery.data.games.map((g) => g.numbers),
            metadata: {
              seed: recQuery.data.seed,
              pool_size: recQuery.data.pool_size,
              model_r2: recQuery.data.model_r2,
            },
          },
        }),
      );
    },
    onSuccess: async (created) => {
      setRegisteredId(created.id);
      await queryClient.invalidateQueries({ queryKey: ["predictions"] });
    },
  });

  const handleGenerate = () => {
    setRegisteredId(null);
    registerMutation.reset();
    setSubmitted({ n_games: nGames, pool_size: poolSize, seed });
    setLabel(`anti-crowding-r${targetRound}-s${seed}`);
  };

  const handleRandomSeed = () => {
    const nextSeed = Math.floor(Math.random() * 90_000) + 10_000;
    setSeed(nextSeed);
    setRegisteredId(null);
    registerMutation.reset();
    setSubmitted({ n_games: nGames, pool_size: poolSize, seed: nextSeed });
    setLabel(`anti-crowding-r${targetRound}-s${nextSeed}`);
  };

  const data = recQuery.data;
  const weightRows = data
    ? Object.entries(data.feature_weights)
        .map(([key, weight]) => ({
          key,
          label: FEATURE_WEIGHT_LABELS[key] ?? key,
          weight,
        }))
        .sort((a, b) => Math.abs(b.weight) - Math.abs(a.weight))
    : [];

  return (
    <div className="space-y-6">
      {/* DS 윤리/통계 고지 배너 */}
      <div className="flex items-start gap-3 rounded-2xl border border-sky-500/30 bg-sky-950/25 p-4 text-xs leading-relaxed text-sky-100">
        <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-sky-400" />
        <div>
          <p className="font-semibold text-white">안티크라우딩 모델의 통계적 원리</p>
          <p className="mt-1 text-sky-200/90">
            {data?.disclaimer ??
              "모든 로또 6/45 조합의 1등 당첨 확률은 1/8,145,060으로 완전히 동일합니다. 안티크라우딩 모델은 당첨 확률을 높이지 않으며, 당첨 시 1등 당첨금을 다른 수동 구매자와 덜 나누도록 인기 패턴을 회피하는 조합을 선별합니다."}
          </p>
        </div>
      </div>

      {/* 생성 파라미터 컨트롤 */}
      <SectionCard
        title="안티크라우딩 조합 생성기"
        subtitle="판매액 정규화 Ridge 회귀 모델로 후보군을 스코어링하고 번호 겹침을 억제해 선별합니다."
      >
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
          <div>
            <label htmlFor="rec-games" className="block text-xs font-medium text-slate-300">
              게임 수 (1~10)
            </label>
            <input
              id="rec-games"
              type="number"
              min={1}
              max={10}
              value={nGames}
              onChange={(e) => setNGames(Math.min(10, Math.max(1, Number(e.target.value) || 1)))}
              className="mt-1.5 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-sm text-white focus:border-sky-500 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="rec-pool" className="block text-xs font-medium text-slate-300">
              후보 풀 크기
            </label>
            <select
              id="rec-pool"
              value={poolSize}
              onChange={(e) => setPoolSize(Number(e.target.value))}
              className="mt-1.5 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-sm text-white focus:border-sky-500 focus:outline-none"
            >
              <option value={500}>500 조합 (빠름)</option>
              <option value={2000}>2,000 조합 (기본)</option>
              <option value={5000}>5,000 조합 (정밀 탐색)</option>
            </select>
          </div>

          <div>
            <label htmlFor="rec-seed" className="block text-xs font-medium text-slate-300">
              난수 시드 (재현성)
            </label>
            <div className="mt-1.5 flex gap-1.5">
              <input
                id="rec-seed"
                type="number"
                value={seed}
                onChange={(e) => setSeed(Number(e.target.value) || 0)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-sm text-white focus:border-sky-500 focus:outline-none"
              />
              <button
                type="button"
                onClick={handleRandomSeed}
                title="무작위 시드"
                className="rounded-lg border border-slate-700 bg-slate-800 px-2.5 text-slate-200 hover:bg-slate-700"
              >
                <Dices className="h-4 w-4" />
              </button>
            </div>
          </div>

          <div className="flex items-end">
            <button
              type="button"
              onClick={handleGenerate}
              disabled={recQuery.isFetching}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-sky-500 px-4 py-2 text-sm font-semibold text-white transition hover:bg-sky-400 disabled:opacity-50"
            >
              <Sparkles className="h-4 w-4" />
              {recQuery.isFetching ? "생성 중..." : "조합 생성"}
            </button>
          </div>
        </div>
      </SectionCard>

      {recQuery.isLoading && <LoadingBlock label="안티크라우딩 모델 학습 및 후보 탐색 중..." />}
      {recQuery.isError && (
        <ErrorBanner error={recQuery.error} onRetry={() => recQuery.refetch()} />
      )}

      {data && (
        <>
          {/* 추천 게임 카드 리스트 */}
          <SectionCard
            title={`추천 ${data.games.length}게임 (예상 크라우딩 배수 낮은 순)`}
            subtitle={`전략 ${data.strategy} · 학습 ${formatNumber(data.trained_rounds)}회차 · R² = ${data.model_r2 !== null ? data.model_r2.toFixed(4) : "n/a"} · pool ${formatNumber(data.pool_size)} · seed ${data.seed}`}
            action={
              <button
                type="button"
                onClick={() => setOmrOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-sky-500/40 bg-sky-500/15 px-3 py-1.5 text-xs font-semibold text-sky-200 transition hover:bg-sky-500/25"
              >
                <LayoutGrid className="h-3.5 w-3.5" aria-hidden="true" />
                실전 OMR 마킹 뷰
              </button>
            }
          >
            <div className="space-y-3">
              {data.games.map((game, idx) => {
                const gameKey = game.numbers.join("-");
                const crowdingTone =
                  game.predicted_crowding_ratio < 0.8
                    ? "emerald"
                    : game.predicted_crowding_ratio < 0.95
                      ? "sky"
                      : "amber";

                return (
                  <div
                    key={gameKey}
                    className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 transition hover:border-slate-700"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex flex-wrap items-center gap-2.5">
                        <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-slate-800 font-mono text-xs font-bold text-slate-200">
                          {GAME_LABELS[idx] ?? idx + 1}
                        </span>
                        <div className="flex flex-wrap items-center gap-2">
                          {game.numbers.map((n) => (
                            <LottoBall key={n} number={n} size="md" />
                          ))}
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        <Badge tone={crowdingTone}>
                          크라우딩 {game.predicted_crowding_ratio.toFixed(3)}x
                        </Badge>
                        <Badge tone="slate">합계 {game.total_sum}</Badge>
                        <Badge tone="slate">&gt;31: {game.high_number_count}개</Badge>
                        <Badge tone="slate">연속 {game.consecutive_pairs}쌍</Badge>
                      </div>
                    </div>

                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {game.reasons.map((reason) => (
                        <span
                          key={reason}
                          className="rounded-md bg-slate-900 px-2.5 py-1 text-[11px] text-slate-300 ring-1 ring-slate-800"
                        >
                          {reason}
                        </span>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>

            {/* 원클릭 예측 원장 사전 등록 바 */}
            <div className="mt-5 rounded-xl border border-emerald-500/25 bg-emerald-950/15 p-4">
              <div className="flex flex-wrap items-end gap-3">
                <div className="w-28">
                  <label htmlFor="reg-round" className="block text-xs font-medium text-slate-300">
                    대상 회차
                  </label>
                  <input
                    id="reg-round"
                    type="number"
                    min={1}
                    value={targetRound}
                    onChange={(e) => setTargetRound(Math.max(1, Number(e.target.value) || 1))}
                    className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-sm text-white"
                  />
                </div>
                <div className="min-w-48 flex-1">
                  <label htmlFor="reg-label" className="block text-xs font-medium text-slate-300">
                    원장 등록 라벨 (회차별 고유값)
                  </label>
                  <input
                    id="reg-label"
                    type="text"
                    value={label}
                    onChange={(e) => setLabel(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-sm text-white"
                  />
                </div>
                <button
                  type="button"
                  onClick={() => registerMutation.mutate()}
                  disabled={registerMutation.isPending || label.trim().length === 0}
                  className="inline-flex items-center gap-2 rounded-lg bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:opacity-50"
                >
                  <BookmarkPlus className="h-4 w-4" />
                  {registerMutation.isPending ? "등록 중..." : "이 조합을 원장에 사전 등록"}
                </button>
              </div>

              {registerMutation.isError && (
                <div className="mt-3">
                  <ErrorBanner error={registerMutation.error} />
                </div>
              )}

              {registeredId !== null && (
                <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200">
                  <span className="inline-flex items-center gap-1.5">
                    <Check className="h-4 w-4 text-emerald-400" />
                    예측 원장(#{registeredId})에 영구 저장되었습니다.
                  </span>
                  <button
                    type="button"
                    onClick={onNavigateToLedger}
                    className="font-semibold text-emerald-300 underline underline-offset-2 hover:text-white"
                  >
                    예측 원장 탭에서 확인 →
                  </button>
                </div>
              )}
            </div>
          </SectionCard>

          {/* 실측 Ridge 피처 가중치 차트 */}
          <SectionCard
            title="실측 Ridge 회귀 표준화 가중치"
            subtitle="양수(장미색)는 수동 쏠림을 유발하는 피처, 음수(에메랄드색)는 수동 구매자가 기피해 당첨금 분할을 줄이는 피처입니다."
            action={
              <span className="inline-flex items-center gap-1 text-xs text-slate-400">
                <Info className="h-3.5 w-3.5" />
                절댓값 순 정렬
              </span>
            }
          >
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={weightRows}
                  layout="vertical"
                  margin={{ top: 4, right: 24, left: 24, bottom: 4 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" horizontal={false} />
                  <XAxis
                    type="number"
                    tick={{ fill: "#94a3b8", fontSize: 11 }}
                    axisLine={{ stroke: "#334155" }}
                    tickFormatter={(v: number) => v.toFixed(2)}
                  />
                  <YAxis
                    type="category"
                    dataKey="label"
                    width={140}
                    tick={{ fill: "#e2e8f0", fontSize: 12 }}
                    axisLine={false}
                    tickLine={false}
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
                    formatter={(value) => [Number(value).toFixed(4), "표준화 가중치"]}
                  />
                  <ReferenceLine x={0} stroke="#64748b" />
                  <Bar
                    dataKey="weight"
                    radius={[4, 4, 4, 4]}
                    activeBar={{ fill: "#c4a4ff", stroke: "#f7f0ff", strokeWidth: 2 }}
                  >
                    {weightRows.map((row) => (
                      <Cell key={row.key} fill={row.weight >= 0 ? "#f43f5e" : "#10b981"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </SectionCard>

          <OmrSlipView
            open={omrOpen}
            onClose={() => setOmrOpen(false)}
            games={data.games.slice(0, 5).map((g) => g.numbers)}
            title={`제 ${targetRound}회 안티크라우딩 OMR 마킹 뷰`}
            subtitle="상위 5게임을 종이 용지 A~E 위치 그대로 마킹할 수 있습니다."
          />
        </>
      )}
    </div>
  );
}
