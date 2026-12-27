import { ApiProblemError, api, unwrap } from "@/api/client";
import { LottoBall } from "@/components/LottoBall";
import { OmrSlipView } from "@/components/OmrSlipView";
import { Badge, ErrorBanner, LoadingBlock } from "@/components/UiPrimitives";
import { useAuth } from "@/lib/auth";
import { formatKrw } from "@/lib/format";
import {
  type RecentPotItem,
  buildPotShareMessage,
  buildPotShareUrl,
  loadRecentPots,
  saveRecentPot,
} from "@/lib/potStorage";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import { ArrowLeft, Check, Dices, LayoutGrid, Link2, Plus, Share2, Users2 } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";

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

function MiniNumberPicker({
  selected,
  onChange,
}: {
  selected: number[];
  onChange: (next: number[]) => void;
}) {
  function toggle(num: number) {
    if (selected.includes(num)) {
      onChange(selected.filter((n) => n !== num));
      return;
    }
    if (selected.length >= 6) return;
    onChange([...selected, num].sort((a, b) => a - b));
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-1.5">
        {selected.length > 0 ? (
          selected.map((n) => <LottoBall key={n} number={n} size="xs" />)
        ) : (
          <span className="text-[11px] text-[var(--text-muted)]">번호 6개를 선택하세요.</span>
        )}
        <button
          type="button"
          onClick={() => onChange(randomSixSorted())}
          className="ml-auto inline-flex items-center gap-1 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2.5 py-1 text-[11px] font-bold text-[var(--text-secondary)]"
        >
          <Dices className="h-3.5 w-3.5" aria-hidden="true" />
          랜덤
        </button>
      </div>
      <div className="grid grid-cols-9 gap-1">
        {Array.from({ length: 45 }, (_, i) => i + 1).map((num) => {
          const active = selected.includes(num);
          return (
            <button
              key={num}
              type="button"
              onClick={() => toggle(num)}
              className={clsx(
                "flex h-8 items-center justify-center rounded-lg font-mono text-[11px] font-bold tabular-nums transition-colors",
                active
                  ? "bg-[var(--brand)] text-white"
                  : "bg-[var(--bg-subtle)] text-[var(--text-primary)] hover:bg-[var(--bg-hover)]",
              )}
            >
              {num}
            </button>
          );
        })}
      </div>
    </div>
  );
}

export function PotPanel({
  initialPotCode = null,
  latestRound,
}: {
  initialPotCode?: string | null;
  latestRound: number | null;
}) {
  const { user } = useAuth();
  const qc = useQueryClient();

  const [activeCode, setActiveCode] = useState<string | null>(
    initialPotCode ? initialPotCode.trim().toUpperCase() : null,
  );
  const [recentPots, setRecentPots] = useState<RecentPotItem[]>(() => loadRecentPots());

  // Join by code
  const [joinCodeInput, setJoinCodeInput] = useState("");

  // Create form
  const [createTitle, setCreateTitle] = useState("");
  const [createRound, setCreateRound] = useState<number>((latestRound ?? 1256) + 1);
  const [createHostName, setCreateHostName] = useState(user?.nickname ?? "");
  const [createNote, setCreateNote] = useState("");
  const [includeHostPick, setIncludeHostPick] = useState(true);
  const [hostNumbers, setHostNumbers] = useState<number[]>(() => randomSixSorted());
  const [createError, setCreateError] = useState<string | null>(null);

  // Add entry inside room
  const [entryName, setEntryName] = useState(user?.nickname ?? "");
  const [entryNumbers, setEntryNumbers] = useState<number[]>(() => randomSixSorted());
  const [entryFeedback, setEntryFeedback] = useState<string | null>(null);
  const [shareCopied, setShareCopied] = useState(false);
  const [omrOpen, setOmrOpen] = useState(false);

  useEffect(() => {
    if (latestRound !== null) {
      setCreateRound(latestRound + 1);
    }
  }, [latestRound]);

  useEffect(() => {
    if (user?.nickname) {
      setCreateHostName((prev) => prev || user.nickname);
      setEntryName((prev) => prev || user.nickname);
    }
  }, [user?.nickname]);

  const myPotsQuery = useQuery({
    queryKey: ["pots", "mine", user?.id],
    enabled: user !== null && activeCode === null,
    queryFn: async () => unwrap(await api.GET("/api/v1/pots/mine")),
  });

  const potQuery = useQuery({
    queryKey: ["pots", "detail", activeCode],
    enabled: activeCode !== null,
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/pots/{invite_code}", {
          params: { path: { invite_code: activeCode ?? "" } },
        }),
      ),
  });

  useEffect(() => {
    if (potQuery.data) {
      const updated = saveRecentPot({
        inviteCode: potQuery.data.invite_code,
        title: potQuery.data.title,
        round: potQuery.data.round,
      });
      setRecentPots(updated);
    }
  }, [potQuery.data]);

  const createMutation = useMutation({
    mutationFn: async () =>
      unwrap(
        await api.POST("/api/v1/pots", {
          body: {
            title: createTitle.trim(),
            round: createRound,
            host_nickname: createHostName.trim() || undefined,
            note: createNote.trim() || undefined,
            initial_numbers: includeHostPick && hostNumbers.length === 6 ? hostNumbers : undefined,
          },
        }),
      ),
    onSuccess: async (created) => {
      setCreateError(null);
      setCreateTitle("");
      setCreateNote("");
      setActiveCode(created.invite_code);
      setRecentPots(
        saveRecentPot({
          inviteCode: created.invite_code,
          title: created.title,
          round: created.round,
        }),
      );
      await qc.invalidateQueries({ queryKey: ["pots", "mine"] });
    },
    onError: (err) => {
      setCreateError(err instanceof ApiProblemError ? err.detail : "로또 팟 생성에 실패했습니다.");
    },
  });

  const addEntryMutation = useMutation({
    mutationFn: async () =>
      unwrap(
        await api.POST("/api/v1/pots/{invite_code}/entries", {
          params: { path: { invite_code: activeCode ?? "" } },
          body: {
            participant_name: entryName.trim() || undefined,
            numbers: entryNumbers,
          },
        }),
      ),
    onSuccess: async () => {
      setEntryFeedback("내 번호를 팟에 추가했어요!");
      setEntryNumbers(randomSixSorted());
      await qc.invalidateQueries({ queryKey: ["pots", "detail", activeCode] });
    },
    onError: (err) => {
      setEntryFeedback(err instanceof ApiProblemError ? err.detail : "참여에 실패했습니다.");
    },
  });

  function handleJoinSubmit(e: FormEvent) {
    e.preventDefault();
    const cleaned = joinCodeInput.trim().toUpperCase();
    if (!cleaned) return;
    setActiveCode(cleaned);
    setJoinCodeInput("");
  }

  async function handleSharePot() {
    const pot = potQuery.data;
    if (!pot) return;
    const url = buildPotShareUrl(pot.invite_code);
    const text = buildPotShareMessage(
      {
        inviteCode: pot.invite_code,
        title: pot.title,
        round: pot.round,
        entryCount: pot.entry_count,
      },
      url,
    );

    if (typeof navigator !== "undefined" && typeof navigator.share === "function") {
      try {
        await navigator.share({ title: `[구나] ${pot.title}`, text, url });
        return;
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") return;
      }
    }
    try {
      await navigator.clipboard?.writeText(text);
      setShareCopied(true);
      window.setTimeout(() => setShareCopied(false), 1800);
    } catch {
      setShareCopied(false);
    }
  }

  // ROOM VIEW
  if (activeCode !== null) {
    const pot = potQuery.data;
    return (
      <div className="space-y-4">
        <div className="flex items-center justify-between gap-2">
          <button
            type="button"
            onClick={() => setActiveCode(null)}
            className="guna-btn-secondary h-9 px-3 text-xs"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            로비로 돌아가기
          </button>
          {pot && (
            <button
              type="button"
              onClick={() => {
                void handleSharePot();
              }}
              className="guna-btn-primary h-9 px-3.5 text-xs"
            >
              {shareCopied ? (
                <>
                  <Check className="h-3.5 w-3.5" aria-hidden="true" />
                  링크 복사됨
                </>
              ) : (
                <>
                  <Share2 className="h-3.5 w-3.5" aria-hidden="true" />
                  단톡방 초대 링크 공유
                </>
              )}
            </button>
          )}
        </div>

        {potQuery.isLoading ? (
          <LoadingBlock label="로또 팟 정보를 불러오는 중..." />
        ) : potQuery.isError ? (
          <ErrorBanner error={potQuery.error} onRetry={() => potQuery.refetch()} />
        ) : pot ? (
          <>
            <section className="guna-card space-y-4 p-4 sm:p-5">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge tone="sky">제 {pot.round}회</Badge>
                    <Badge tone="slate">초대 코드 {pot.invite_code}</Badge>
                    <Badge
                      tone={
                        pot.status === "won"
                          ? "emerald"
                          : pot.status === "pending"
                            ? "amber"
                            : "slate"
                      }
                    >
                      {pot.status === "won"
                        ? "당첨!"
                        : pot.status === "pending"
                          ? "추첨 대기"
                          : "다음 기회에"}
                    </Badge>
                  </div>
                  <h2 className="mt-2 text-lg font-extrabold text-[var(--text-primary)]">
                    {pot.title}
                  </h2>
                  <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
                    방장 {pot.host_nickname}
                    {pot.note ? ` · ${pot.note}` : ""}
                  </p>
                </div>

                {pot.entries.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setOmrOpen(true)}
                    className="guna-btn-secondary h-9 px-3 text-xs"
                  >
                    <LayoutGrid className="h-3.5 w-3.5" aria-hidden="true" />
                    OMR 마킹 뷰
                  </button>
                )}
              </div>

              {/* KPI Strip */}
              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                <div className="guna-subtle p-3">
                  <p className="text-[11px] text-[var(--text-muted)]">참여 인원</p>
                  <p className="mt-1 font-mono text-sm font-extrabold text-[var(--text-primary)] tabular-nums">
                    {pot.participant_count}명
                  </p>
                </div>
                <div className="guna-subtle p-3">
                  <p className="text-[11px] text-[var(--text-muted)]">총 게임 · 구매액</p>
                  <p className="mt-1 font-mono text-sm font-extrabold text-[var(--text-primary)] tabular-nums">
                    {pot.entry_count}게임 · {formatKrw(pot.total_cost_krw)}
                  </p>
                </div>
                <div className="guna-subtle p-3">
                  <p className="text-[11px] text-[var(--text-muted)]">총 세후 당첨금</p>
                  <p className="mt-1 font-mono text-sm font-extrabold text-emerald-600 dark:text-emerald-400 tabular-nums">
                    {formatKrw(pot.total_net_prize_krw)}
                  </p>
                </div>
                <div className="guna-subtle p-3">
                  <p className="text-[11px] text-[var(--text-muted)]">1인당 균등 분배</p>
                  <p className="mt-1 font-mono text-sm font-extrabold text-[var(--brand)] tabular-nums">
                    {formatKrw(pot.per_person_net_prize_krw)}
                  </p>
                </div>
              </div>

              {pot.winning_numbers && (
                <div className="flex flex-wrap items-center gap-1.5 border-t border-[var(--border-default)] pt-3 text-xs">
                  <span className="mr-1 font-bold text-[var(--text-secondary)]">당첨번호</span>
                  {pot.winning_numbers.map((n) => (
                    <LottoBall key={n} number={n} size="xs" />
                  ))}
                  {pot.bonus_number !== null && pot.bonus_number !== undefined && (
                    <>
                      <span className="px-0.5 font-bold text-[var(--text-muted)]">+</span>
                      <LottoBall number={pot.bonus_number} size="xs" isBonus />
                    </>
                  )}
                </div>
              )}
            </section>

            {/* Entries List */}
            <section className="guna-card space-y-2.5 p-4 sm:p-5">
              <h3 className="text-sm font-extrabold text-[var(--text-primary)]">
                참여 조합 ({pot.entry_count}/{pot.max_entries})
              </h3>
              {pot.entries.length === 0 ? (
                <p className="py-4 text-center text-xs text-[var(--text-muted)]">
                  아직 등록된 번호가 없어요. 아래에서 첫 번호를 얹어보세요!
                </p>
              ) : (
                pot.entries.map((entry) => {
                  const matchedSet = new Set(entry.matched_numbers);
                  return (
                    <div
                      key={entry.id}
                      className="guna-subtle flex flex-wrap items-center justify-between gap-2 px-3 py-2.5"
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-xs font-extrabold text-[var(--text-primary)]">
                          {entry.participant_name}
                        </span>
                        <div className="flex flex-wrap gap-1">
                          {entry.numbers.map((n) => (
                            <LottoBall
                              key={n}
                              number={n}
                              size="xs"
                              matched={
                                matchedSet.has(n) || (entry.bonus_matched && n === pot.bonus_number)
                              }
                              muted={
                                pot.status !== "pending" &&
                                !matchedSet.has(n) &&
                                !(entry.bonus_matched && n === pot.bonus_number)
                              }
                            />
                          ))}
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge tone={entry.rank !== null ? "emerald" : "slate"}>
                          {entry.result_label}
                        </Badge>
                        {entry.net_prize_krw > 0 && (
                          <span className="font-mono text-xs font-bold text-emerald-600 dark:text-emerald-400 tabular-nums">
                            {formatKrw(entry.net_prize_krw)}
                          </span>
                        )}
                      </div>
                    </div>
                  );
                })
              )}
            </section>

            {/* Join / Add Entry Form */}
            {pot.entry_count < pot.max_entries && (
              <section className="guna-card space-y-3 p-4 sm:p-5">
                <h3 className="text-sm font-extrabold text-[var(--text-primary)]">
                  이 팟에 내 번호 얹기 (무로그인 참여 가능)
                </h3>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    setEntryFeedback(null);
                    addEntryMutation.mutate();
                  }}
                  className="space-y-3"
                >
                  <input
                    type="text"
                    required={!user}
                    maxLength={40}
                    value={entryName}
                    onChange={(e) => setEntryName(e.target.value)}
                    placeholder="참여자 닉네임 (예: 김대리)"
                    className="guna-input text-xs"
                  />
                  <MiniNumberPicker selected={entryNumbers} onChange={setEntryNumbers} />
                  <button
                    type="submit"
                    disabled={addEntryMutation.isPending || entryNumbers.length !== 6}
                    className="guna-btn-primary h-10 w-full text-xs sm:text-sm"
                  >
                    <Plus className="h-4 w-4" aria-hidden="true" />
                    {addEntryMutation.isPending ? "등록 중..." : "내 번호 얹기"}
                  </button>
                  {entryFeedback && (
                    <p className="text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                      {entryFeedback}
                    </p>
                  )}
                </form>
              </section>
            )}

            <OmrSlipView
              open={omrOpen}
              onClose={() => setOmrOpen(false)}
              games={pot.entries.slice(0, 5).map((e) => e.numbers)}
              title={`${pot.title} OMR 마킹 뷰`}
              subtitle="상위 5게임을 종이 용지 A~E 위치 그대로 옮겨 칠해보세요."
            />
          </>
        ) : null}
      </div>
    );
  }

  // LOBBY VIEW
  return (
    <div className="space-y-4">
      {/* Join by Invite Code */}
      <section className="guna-card space-y-3 p-4 sm:p-5">
        <div>
          <h2 className="flex items-center gap-1.5 text-base font-extrabold text-[var(--text-primary)]">
            <Users2 className="h-4 w-4 text-[var(--brand)]" aria-hidden="true" />
            단톡방 로또 팟
          </h2>
          <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
            링크 하나로 친구·직장 동료와 번호를 모으고, 당첨 시 세후 1인당 균등 분배액까지 자동
            계산해요.
          </p>
        </div>
        <form onSubmit={handleJoinSubmit} className="flex gap-2">
          <input
            type="text"
            maxLength={16}
            value={joinCodeInput}
            onChange={(e) => setJoinCodeInput(e.target.value)}
            placeholder="초대 코드 입력 (예: AB12CD34)"
            className="guna-input flex-1 text-xs uppercase"
          />
          <button type="submit" className="guna-btn-secondary h-10 shrink-0 px-4 text-xs">
            <Link2 className="h-3.5 w-3.5" aria-hidden="true" />
            입장
          </button>
        </form>
      </section>

      {/* Create New Pot */}
      <section className="guna-card space-y-3 p-4 sm:p-5">
        <h3 className="text-sm font-extrabold text-[var(--text-primary)]">새 로또 팟 만들기</h3>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            setCreateError(null);
            createMutation.mutate();
          }}
          className="space-y-3"
        >
          <input
            type="text"
            required
            maxLength={80}
            value={createTitle}
            onChange={(e) => setCreateTitle(e.target.value)}
            placeholder="팟 이름 (예: 우리팀 2027 신년 회식 팟)"
            className="guna-input text-xs"
          />
          <div className="grid grid-cols-2 gap-2">
            <input
              type="text"
              required={!user}
              maxLength={40}
              value={createHostName}
              onChange={(e) => setCreateHostName(e.target.value)}
              placeholder="방장 닉네임"
              className="guna-input text-xs"
            />
            <input
              type="number"
              min={1}
              value={createRound}
              onChange={(e) => setCreateRound(Math.max(1, Number(e.target.value) || 1))}
              aria-label="대상 회차"
              className="guna-input font-mono text-xs font-bold tabular-nums"
            />
          </div>
          <input
            type="text"
            maxLength={200}
            value={createNote}
            onChange={(e) => setCreateNote(e.target.value)}
            placeholder="한 줄 메모 (선택, 예: 1등 나오면 제주도!)"
            className="guna-input text-xs"
          />

          <label className="flex items-center gap-2 text-xs font-semibold text-[var(--text-secondary)]">
            <input
              type="checkbox"
              checked={includeHostPick}
              onChange={(e) => setIncludeHostPick(e.target.checked)}
              className="h-4 w-4 rounded accent-[var(--brand)]"
            />
            내(방장) 번호 1게임도 함께 등록하기
          </label>

          {includeHostPick && <MiniNumberPicker selected={hostNumbers} onChange={setHostNumbers} />}

          {createError && <p className="text-xs font-semibold text-rose-500">{createError}</p>}

          <button
            type="submit"
            disabled={
              createMutation.isPending ||
              !createTitle.trim() ||
              (includeHostPick && hostNumbers.length !== 6)
            }
            className="guna-btn-primary h-11 w-full text-sm"
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            {createMutation.isPending ? "생성 중..." : "로또 팟 열고 초대 링크 받기"}
          </button>
        </form>
      </section>

      {/* My Pots (logged in) */}
      {user && (myPotsQuery.data?.items.length ?? 0) > 0 && (
        <section className="guna-card space-y-2.5 p-4">
          <h3 className="text-sm font-extrabold text-[var(--text-primary)]">내가 참여한 팟</h3>
          {myPotsQuery.data?.items.map((pot) => (
            <button
              key={pot.invite_code}
              type="button"
              onClick={() => setActiveCode(pot.invite_code)}
              className="guna-subtle flex w-full items-center justify-between gap-2 px-3.5 py-2.5 text-left transition-colors hover:bg-[var(--bg-hover)]"
            >
              <div className="min-w-0">
                <p className="truncate text-xs font-extrabold text-[var(--text-primary)]">
                  {pot.title}
                </p>
                <p className="text-[11px] text-[var(--text-muted)] tabular-nums">
                  제 {pot.round}회 · {pot.participant_count}명 · {pot.entry_count}게임 ·{" "}
                  {pot.invite_code}
                </p>
              </div>
              <Badge tone={pot.status === "won" ? "emerald" : "slate"}>
                {pot.status === "won" ? "당첨" : pot.status === "pending" ? "대기" : "마감"}
              </Badge>
            </button>
          ))}
        </section>
      )}

      {/* Recent Pots (localStorage) */}
      {recentPots.length > 0 && (
        <section className="guna-card space-y-2.5 p-4">
          <h3 className="text-sm font-extrabold text-[var(--text-primary)]">최근 방문한 팟</h3>
          <div className="space-y-2">
            {recentPots.map((pot) => (
              <button
                key={pot.inviteCode}
                type="button"
                onClick={() => setActiveCode(pot.inviteCode)}
                className="guna-subtle flex w-full items-center justify-between gap-2 px-3.5 py-2 text-left text-xs hover:bg-[var(--bg-hover)]"
              >
                <span className="truncate font-bold text-[var(--text-primary)]">{pot.title}</span>
                <span className="shrink-0 font-mono text-[11px] font-semibold text-[var(--brand)] tabular-nums">
                  {pot.round}회 · {pot.inviteCode}
                </span>
              </button>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
