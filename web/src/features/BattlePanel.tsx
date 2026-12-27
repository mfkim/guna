import { ApiProblemError, api, unwrap } from "@/api/client";
import { BadgeAvatar, CompactBadgeTags } from "@/components/BadgeAvatar";
import { LottoBall } from "@/components/LottoBall";
import { Badge, ErrorBanner, LoadingBlock } from "@/components/UiPrimitives";
import { useAuth } from "@/lib/auth";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import { Crown, Dices, Flame, Medal, Send, Trophy, Users } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";

type BattleView = "current" | "leaderboard";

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

export function BattlePanel({ onSelectUser }: { onSelectUser: (userId: number) => void }) {
  const { user, openAuthModal } = useAuth();
  const qc = useQueryClient();

  const [view, setView] = useState<BattleView>("current");
  const [selectedNumbers, setSelectedNumbers] = useState<number[]>([]);
  const [motto, setMotto] = useState("");
  const [feedback, setFeedback] = useState<{ tone: "ok" | "err"; text: string } | null>(null);

  const currentQuery = useQuery({
    queryKey: ["battle", "current", user?.id],
    queryFn: async () => unwrap(await api.GET("/api/v1/battle/current")),
  });

  const leaderboardQuery = useQuery({
    queryKey: ["battle", "leaderboard"],
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/battle/leaderboard", { params: { query: { limit: 30 } } })),
  });

  useEffect(() => {
    const myEntry = currentQuery.data?.my_entry;
    if (myEntry) {
      setSelectedNumbers(myEntry.numbers);
      setMotto(myEntry.motto ?? "");
    }
  }, [currentQuery.data?.my_entry]);

  const upsertMutation = useMutation({
    mutationFn: async () =>
      unwrap(
        await api.POST("/api/v1/battle/entries", {
          body: {
            round: currentQuery.data?.target_round,
            numbers: selectedNumbers,
            motto: motto.trim() ? motto.trim() : undefined,
          },
        }),
      ),
    onSuccess: async (saved) => {
      setFeedback({
        tone: "ok",
        text: `제 ${saved.round}회 배틀 출사표를 등록했어요! 추첨 후 자동 채점됩니다.`,
      });
      await Promise.all([
        qc.invalidateQueries({ queryKey: ["battle", "current"] }),
        qc.invalidateQueries({ queryKey: ["battle", "leaderboard"] }),
      ]);
    },
    onError: (err) => {
      setFeedback({
        tone: "err",
        text: err instanceof ApiProblemError ? err.detail : "출사표 등록에 실패했습니다.",
      });
    },
  });

  function toggleNum(num: number) {
    setSelectedNumbers((prev) => {
      if (prev.includes(num)) return prev.filter((n) => n !== num);
      if (prev.length >= 6) return prev;
      return [...prev, num].sort((a, b) => a - b);
    });
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setFeedback(null);
    if (!user) {
      openAuthModal("주간 예측 배틀에 참여하고 명예의 전당에 이름을 올려보세요!");
      return;
    }
    if (selectedNumbers.length !== 6) {
      setFeedback({ tone: "err", text: "번호 6개를 모두 선택해 주세요." });
      return;
    }
    upsertMutation.mutate();
  }

  const current = currentQuery.data;

  return (
    <div className="space-y-4">
      {/* Hero Banner */}
      <section className="guna-card space-y-4 p-4 sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-1.5">
              <Badge tone="sky">
                <Flame className="h-3 w-3" aria-hidden="true" />
                {current ? `제 ${current.target_round}회 예측 배틀` : "주간 예측 배틀"}
              </Badge>
              {current && (
                <Badge tone="slate">
                  <Users className="h-3 w-3" aria-hidden="true" />
                  {current.participant_count}명 도전 중
                </Badge>
              )}
            </div>
            <h2 className="mt-2 text-lg font-extrabold tracking-tight text-[var(--text-primary)]">
              이번 주 로또, 누가 제일 잘 맞힐까?
            </h2>
            <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
              회차당 1조합만 제출 가능 · 1등 1,000P / 2등 300P / 3등 100P / 4등 30P / 5등 10P / 2개
              적중 3P
            </p>
          </div>
          {current?.my_entry && <Badge tone="emerald">참여 완료</Badge>}
        </div>

        {/* Picker Form */}
        <form
          onSubmit={handleSubmit}
          className="space-y-3 border-t border-[var(--border-default)] pt-3.5"
        >
          <div className="flex flex-wrap items-center gap-2">
            {selectedNumbers.length > 0 ? (
              selectedNumbers.map((n) => <LottoBall key={n} number={n} size="sm" />)
            ) : (
              <span className="text-xs font-medium text-[var(--text-muted)]">
                아래에서 번호 6개를 골라주세요.
              </span>
            )}
            <span className="ml-auto font-mono text-xs font-bold text-[var(--text-secondary)] tabular-nums">
              {selectedNumbers.length}/6
            </span>
          </div>

          <div className="grid grid-cols-9 gap-1 sm:gap-1.5">
            {Array.from({ length: 45 }, (_, i) => i + 1).map((num) => {
              const picked = selectedNumbers.includes(num);
              return (
                <button
                  key={num}
                  type="button"
                  onClick={() => toggleNum(num)}
                  className={clsx(
                    "flex h-8 items-center justify-center rounded-lg font-mono text-xs font-bold tabular-nums transition-all active:scale-95 sm:h-9",
                    picked
                      ? "bg-[var(--brand)] text-white shadow-xs"
                      : "bg-[var(--bg-subtle)] text-[var(--text-primary)] hover:bg-[var(--bg-hover)]",
                  )}
                >
                  {num}
                </button>
              );
            })}
          </div>

          <input
            type="text"
            maxLength={60}
            value={motto}
            onChange={(e) => setMotto(e.target.value)}
            placeholder="한 줄 출사표 (예: 이번 주는 끝수 7 밀고 갑니다!)"
            className="guna-input text-xs"
          />

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setSelectedNumbers(randomSixSorted())}
              className="guna-btn-secondary h-10 px-3.5 text-xs"
            >
              <Dices className="h-4 w-4" aria-hidden="true" />
              랜덤 6개
            </button>
            <button
              type="submit"
              disabled={upsertMutation.isPending}
              className="guna-btn-primary h-10 flex-1 px-4 text-xs sm:text-sm"
            >
              <Send className="h-4 w-4" aria-hidden="true" />
              {upsertMutation.isPending
                ? "등록 중..."
                : current?.my_entry
                  ? "내 예측 수정하기"
                  : "이번 주 예측 제출하기"}
            </button>
          </div>

          {feedback && (
            <p
              className={clsx(
                "rounded-xl px-3 py-2 text-xs font-semibold",
                feedback.tone === "ok"
                  ? "bg-[var(--success-soft)] text-emerald-700 dark:text-emerald-200"
                  : "bg-[var(--danger-soft)] text-rose-700 dark:text-rose-200",
              )}
            >
              {feedback.text}
            </p>
          )}
        </form>
      </section>

      {/* Switch: Current Entries vs Leaderboard */}
      <div className="guna-card grid grid-cols-2 gap-1 p-1.5">
        <button
          type="button"
          onClick={() => setView("current")}
          className={clsx(
            "flex h-9 items-center justify-center gap-1.5 rounded-xl text-xs font-bold transition-colors",
            view === "current"
              ? "bg-[var(--brand)] text-white shadow-xs"
              : "text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]",
          )}
        >
          <Flame className="h-3.5 w-3.5" aria-hidden="true" />
          이번 주 출사표
        </button>
        <button
          type="button"
          onClick={() => setView("leaderboard")}
          className={clsx(
            "flex h-9 items-center justify-center gap-1.5 rounded-xl text-xs font-bold transition-colors",
            view === "leaderboard"
              ? "bg-[var(--brand)] text-white shadow-xs"
              : "text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]",
          )}
        >
          <Trophy className="h-3.5 w-3.5" aria-hidden="true" />
          명예의 전당
        </button>
      </div>

      {view === "current" && (
        <section className="space-y-3">
          {currentQuery.isLoading ? (
            <LoadingBlock label="배틀 출사표를 불러오는 중..." />
          ) : currentQuery.isError ? (
            <ErrorBanner error={currentQuery.error} />
          ) : (current?.entries.length ?? 0) === 0 ? (
            <div className="guna-card py-10 text-center">
              <p className="text-sm font-bold text-[var(--text-primary)]">
                이번 주 첫 번째 도전자가 되어보세요!
              </p>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                번호 6개를 선택해 제출하면 추첨 후 자동 채점됩니다.
              </p>
            </div>
          ) : (
            current?.entries.map((entry) => (
              <article key={entry.id} className="guna-card space-y-2.5 p-4">
                <div className="flex items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => onSelectUser(entry.author.user_id)}
                    className="flex min-w-0 items-center gap-2 text-left"
                  >
                    <BadgeAvatar
                      nickname={entry.author.nickname}
                      avatarUrl={entry.author.avatar_url}
                      frameCode={entry.author.frame_code}
                      size="sm"
                    />
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="truncate text-xs font-bold text-[var(--text-primary)]">
                          {entry.author.nickname}
                        </span>
                        <CompactBadgeTags
                          compactRankTag={entry.author.compact_rank_tag}
                          compactTotalTag={entry.author.compact_total_tag}
                          bestRank={entry.author.best_rank}
                        />
                      </div>
                    </div>
                  </button>
                  {user?.id === entry.author.user_id && <Badge tone="sky">내 픽</Badge>}
                </div>

                <div className="flex flex-wrap gap-1.5">
                  {entry.numbers.map((n) => (
                    <LottoBall key={n} number={n} size="xs" />
                  ))}
                </div>

                {entry.motto && (
                  <p className="text-xs text-[var(--text-secondary)]">“{entry.motto}”</p>
                )}
              </article>
            ))
          )}

          {/* Last Round Top 10 Snapshot */}
          {current && current.last_round_top.length > 0 && current.latest_scored_round && (
            <section className="guna-card space-y-3 p-4">
              <h3 className="text-sm font-extrabold text-[var(--text-primary)]">
                지난 제 {current.latest_scored_round}회 TOP 결과
              </h3>
              <div className="space-y-2">
                {current.last_round_top.slice(0, 5).map((row, idx) => (
                  <div
                    key={row.id}
                    className="guna-subtle flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-xs"
                  >
                    <div className="flex items-center gap-2">
                      <span className="w-5 text-center font-mono font-extrabold text-[var(--text-muted)]">
                        {idx + 1}
                      </span>
                      <button
                        type="button"
                        onClick={() => onSelectUser(row.author.user_id)}
                        className="font-bold text-[var(--text-primary)] hover:underline"
                      >
                        {row.author.nickname}
                      </button>
                      <Badge tone={row.rank !== null ? "emerald" : "slate"}>
                        {row.rank !== null ? `${row.rank}등` : `${row.matches ?? 0}개 적중`}
                      </Badge>
                    </div>
                    <span className="font-mono font-extrabold text-[var(--brand)] tabular-nums">
                      {row.points ?? 0}P
                    </span>
                  </div>
                ))}
              </div>
            </section>
          )}
        </section>
      )}

      {view === "leaderboard" && (
        <section className="space-y-2.5">
          {leaderboardQuery.isLoading ? (
            <LoadingBlock label="명예의 전당을 불러오는 중..." />
          ) : leaderboardQuery.isError ? (
            <ErrorBanner error={leaderboardQuery.error} />
          ) : (leaderboardQuery.data?.items.length ?? 0) === 0 ? (
            <div className="guna-card py-10 text-center">
              <p className="text-sm font-bold text-[var(--text-primary)]">
                아직 채점된 배틀 기록이 없어요
              </p>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                첫 추첨이 끝나면 포인트 순위가 여기에 올라옵니다.
              </p>
            </div>
          ) : (
            leaderboardQuery.data?.items.map((row) => {
              const isTop1 = row.position === 1;
              const isTop2 = row.position === 2;
              const isTop3 = row.position === 3;
              return (
                <article
                  key={row.author.user_id}
                  className={clsx(
                    "guna-card flex items-center justify-between gap-3 p-3.5",
                    isTop1 && "border-amber-400/60 bg-amber-500/8",
                    isTop2 && "border-slate-400/50 bg-slate-500/6",
                    isTop3 && "border-orange-400/50 bg-orange-500/6",
                  )}
                >
                  <div className="flex min-w-0 items-center gap-2.5">
                    <span
                      className={clsx(
                        "inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full font-mono text-xs font-black",
                        isTop1
                          ? "bg-amber-400 text-slate-950"
                          : isTop2
                            ? "bg-slate-300 text-slate-900"
                            : isTop3
                              ? "bg-orange-400 text-white"
                              : "bg-[var(--bg-subtle)] text-[var(--text-secondary)]",
                      )}
                    >
                      {isTop1 ? (
                        <Crown className="h-3.5 w-3.5" aria-hidden="true" />
                      ) : isTop2 || isTop3 ? (
                        <Medal className="h-3.5 w-3.5" aria-hidden="true" />
                      ) : (
                        row.position
                      )}
                    </span>
                    <button
                      type="button"
                      onClick={() => onSelectUser(row.author.user_id)}
                      className="flex min-w-0 items-center gap-2 text-left"
                    >
                      <BadgeAvatar
                        nickname={row.author.nickname}
                        avatarUrl={row.author.avatar_url}
                        frameCode={row.author.frame_code}
                        size="sm"
                      />
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-1">
                          <span className="truncate text-xs font-extrabold text-[var(--text-primary)]">
                            {row.author.nickname}
                          </span>
                          <CompactBadgeTags
                            compactRankTag={row.author.compact_rank_tag}
                            compactTotalTag={row.author.compact_total_tag}
                            bestRank={row.author.best_rank}
                          />
                        </div>
                        <p className="text-[11px] text-[var(--text-muted)] tabular-nums">
                          {row.rounds_participated}회 참여 · 당첨 {row.hit_count}회 · 총{" "}
                          {row.total_matches}개 적중
                        </p>
                      </div>
                    </button>
                  </div>
                  <div className="shrink-0 text-right">
                    <p className="font-mono text-sm font-black text-[var(--brand)] tabular-nums">
                      {row.total_points}P
                    </p>
                    {row.best_rank !== null && (
                      <p className="text-[10px] font-bold text-emerald-600 dark:text-emerald-400">
                        최고 {row.best_rank}등
                      </p>
                    )}
                  </div>
                </article>
              );
            })
          )}
        </section>
      )}
    </div>
  );
}
