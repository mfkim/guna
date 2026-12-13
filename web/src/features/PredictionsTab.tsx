import { api, unwrap } from "@/api/client";
import { LottoBall } from "@/components/LottoBall";
import { Badge, ErrorBanner, LoadingBlock, SectionCard } from "@/components/UiPrimitives";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import { BookCheck, Plus, Shuffle, Trash2 } from "lucide-react";
import { useState } from "react";

export function PredictionsTab({ latestRound }: { latestRound: number | null }) {
  const queryClient = useQueryClient();
  const [filterRound, setFilterRound] = useState<string>("");

  const [showComposer, setShowComposer] = useState(false);
  const [round, setRound] = useState((latestRound ?? 1254) + 1);
  const [label, setLabel] = useState("");
  const [selectedNums, setSelectedNums] = useState<number[]>([]);
  const [draftGames, setDraftGames] = useState<number[][]>([]);

  const parsedFilter = filterRound.trim() === "" ? undefined : Number(filterRound);

  const listQuery = useQuery({
    queryKey: ["predictions", parsedFilter ?? "all"],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/predictions", {
          params: {
            query:
              parsedFilter !== undefined && !Number.isNaN(parsedFilter)
                ? { round: parsedFilter }
                : {},
          },
        }),
      ),
  });

  const createMutation = useMutation({
    mutationFn: async () =>
      unwrap(
        await api.POST("/api/v1/predictions", {
          body: {
            round,
            label: label.trim() || `manual-r${round}-${Date.now().toString().slice(-4)}`,
            strategy: "manual_picker",
            games: draftGames,
            metadata: { source: "web_manual_picker" },
          },
        }),
      ),
    onSuccess: async () => {
      setDraftGames([]);
      setSelectedNums([]);
      setLabel("");
      setShowComposer(false);
      await queryClient.invalidateQueries({ queryKey: ["predictions"] });
    },
  });

  const toggleNumber = (n: number) => {
    setSelectedNums((prev) => {
      if (prev.includes(n)) {
        return prev.filter((x) => x !== n);
      }
      if (prev.length >= 6) {
        return prev;
      }
      return [...prev, n].sort((a, b) => a - b);
    });
  };

  const quickPick = () => {
    const pool = Array.from({ length: 45 }, (_, i) => i + 1);
    const chosen: number[] = [];
    while (chosen.length < 6) {
      const idx = Math.floor(Math.random() * pool.length);
      const picked = pool.splice(idx, 1)[0];
      if (picked !== undefined) {
        chosen.push(picked);
      }
    }
    setSelectedNums(chosen.sort((a, b) => a - b));
  };

  const addDraftGame = () => {
    if (selectedNums.length !== 6) return;
    setDraftGames((prev) => [...prev, [...selectedNums]]);
    setSelectedNums([]);
  };

  return (
    <div className="space-y-6">
      {/* 상단 필터 및 수동 등록 토글 */}
      <SectionCard
        title="예측 원장 · 자동 채점"
        subtitle="추첨 전에 사전 등록한 조합을 PostgreSQL에 영구 보관하고, 해당 회차 데이터 적재 시 자동으로 1~5등·낙첨을 채점합니다."
        action={
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="number"
              min={1}
              placeholder="회차 필터 (전체)"
              value={filterRound}
              onChange={(e) => setFilterRound(e.target.value)}
              aria-label="회차 필터"
              className="w-36 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-xs text-white placeholder:text-slate-500"
            />
            <button
              type="button"
              onClick={() => setShowComposer((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-sky-400"
            >
              <Plus className="h-3.5 w-3.5" />
              {showComposer ? "작성 닫기" : "수동 조합 등록"}
            </button>
          </div>
        }
      >
        {showComposer && (
          <div className="mb-6 rounded-xl border border-slate-700/80 bg-slate-950/75 p-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div>
                <label htmlFor="man-round" className="block text-xs text-slate-400">
                  대상 회차
                </label>
                <input
                  id="man-round"
                  type="number"
                  min={1}
                  value={round}
                  onChange={(e) => setRound(Math.max(1, Number(e.target.value) || 1))}
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 font-mono text-sm text-white"
                />
              </div>
              <div className="sm:col-span-2">
                <label htmlFor="man-label" className="block text-xs text-slate-400">
                  라벨 (비워두면 자동 생성)
                </label>
                <input
                  id="man-label"
                  type="text"
                  placeholder="예: my-lucky-1255"
                  value={label}
                  onChange={(e) => setLabel(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 font-mono text-sm text-white"
                />
              </div>
            </div>

            <div className="mt-4">
              <div className="mb-2 flex items-center justify-between text-xs text-slate-400">
                <span>번호 6개 선택 ({selectedNums.length}/6)</span>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={quickPick}
                    className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-slate-200 hover:bg-slate-700"
                  >
                    <Shuffle className="h-3 w-3" />
                    랜덤 6개
                  </button>
                  <button
                    type="button"
                    onClick={addDraftGame}
                    disabled={selectedNums.length !== 6}
                    className="rounded-md bg-emerald-500 px-2.5 py-1 font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-40"
                  >
                    게임 추가
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-9 gap-1.5 sm:grid-cols-15">
                {Array.from({ length: 45 }, (_, i) => i + 1).map((n) => {
                  const active = selectedNums.includes(n);
                  return (
                    <button
                      key={n}
                      type="button"
                      onClick={() => toggleNumber(n)}
                      className={clsx(
                        "h-8 rounded-lg font-mono text-xs font-semibold tabular-nums transition",
                        active
                          ? "bg-sky-500 text-slate-950 ring-2 ring-sky-300"
                          : "border border-slate-800 bg-slate-900 text-slate-300 hover:border-slate-600",
                      )}
                    >
                      {n}
                    </button>
                  );
                })}
              </div>
            </div>

            {draftGames.length > 0 && (
              <div className="mt-4 space-y-2 border-t border-slate-800 pt-3">
                {draftGames.map((nums, idx) => (
                  <div
                    key={`${nums.join("-")}-${idx}`}
                    className="flex items-center justify-between rounded-lg bg-slate-900/90 px-3 py-2"
                  >
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs text-slate-400">#{idx + 1}</span>
                      {nums.map((n) => (
                        <LottoBall key={n} number={n} size="sm" />
                      ))}
                    </div>
                    <button
                      type="button"
                      onClick={() => setDraftGames((prev) => prev.filter((_, i) => i !== idx))}
                      className="text-slate-500 hover:text-rose-400"
                      aria-label="게임 삭제"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                ))}

                <div className="flex justify-end pt-2">
                  <button
                    type="button"
                    onClick={() => createMutation.mutate()}
                    disabled={createMutation.isPending}
                    className="rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-50"
                  >
                    {createMutation.isPending
                      ? "저장 중..."
                      : `${draftGames.length}게임 원장에 저장`}
                  </button>
                </div>
              </div>
            )}

            {createMutation.isError && (
              <div className="mt-3">
                <ErrorBanner error={createMutation.error} />
              </div>
            )}
          </div>
        )}

        {listQuery.isLoading && <LoadingBlock label="예측 원장을 불러오는 중..." />}
        {listQuery.isError && (
          <ErrorBanner error={listQuery.error} onRetry={() => listQuery.refetch()} />
        )}

        {listQuery.data && listQuery.data.items.length === 0 && (
          <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-800 py-12 text-center">
            <BookCheck className="h-8 w-8 text-slate-600" />
            <p className="mt-3 text-sm font-medium text-slate-300">등록된 예측 조합이 없습니다</p>
            <p className="mt-1 text-xs text-slate-500">
              안티크라우딩 랩에서 추천 조합을 원클릭 등록하거나 위 버튼으로 수동 등록해 보세요.
            </p>
          </div>
        )}

        {listQuery.data && listQuery.data.items.length > 0 && (
          <div className="space-y-4">
            {listQuery.data.items.map((item) => {
              const winSet = new Set(item.winning_numbers ?? []);
              const bonusNum = item.bonus_number ?? null;

              return (
                <article
                  key={item.id}
                  className="rounded-xl border border-slate-800 bg-slate-950/60 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/70 pb-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-sm font-bold text-white">
                        제 {item.round}회
                      </span>
                      <span className="font-mono text-xs text-sky-300">{item.label}</span>
                      <Badge tone="slate">{item.strategy}</Badge>
                      <Badge tone={item.scored ? "emerald" : "amber"}>
                        {item.scored ? "채점 완료" : "추첨 대기"}
                      </Badge>
                    </div>
                    <span className="font-mono text-[11px] text-slate-500">
                      {new Date(item.created_at).toLocaleString("ko-KR")}
                    </span>
                  </div>

                  {item.scored && item.winning_numbers && (
                    <div className="mt-3 flex flex-wrap items-center gap-2 rounded-lg bg-slate-900/80 px-3 py-2 text-xs">
                      <span className="text-slate-400">실제 당첨번호:</span>
                      {item.winning_numbers.map((n) => (
                        <LottoBall key={n} number={n} size="sm" />
                      ))}
                      {bonusNum !== null && (
                        <>
                          <span className="text-slate-500">+</span>
                          <LottoBall number={bonusNum} size="sm" isBonus />
                        </>
                      )}
                    </div>
                  )}

                  <div className="mt-3 space-y-2">
                    {item.games.map((g) => (
                      <div
                        key={`${item.id}-${g.game_label}`}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-900/50 px-3 py-2"
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="w-5 font-mono text-xs font-bold text-slate-400">
                            {g.game_label}
                          </span>
                          {g.numbers.map((n) => (
                            <LottoBall
                              key={n}
                              number={n}
                              size="sm"
                              muted={item.scored && !winSet.has(n) && n !== bonusNum}
                            />
                          ))}
                        </div>
                        <div className="flex items-center gap-2">
                          {g.matches !== null && g.matches !== undefined && (
                            <span className="font-mono text-xs text-slate-400">
                              {g.matches}개 일치
                            </span>
                          )}
                          <Badge
                            tone={
                              g.rank !== null && g.rank !== undefined
                                ? "emerald"
                                : item.scored
                                  ? "slate"
                                  : "amber"
                            }
                          >
                            {g.result_label}
                          </Badge>
                        </div>
                      </div>
                    ))}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </SectionCard>
    </div>
  );
}
