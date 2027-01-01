import { useMutation, useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import {
  ArrowRight,
  Bookmark,
  Check,
  CheckCircle2,
  Copy,
  Dices,
  RefreshCw,
  ShoppingBag,
  Table2,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, unwrap } from "@/api/client";
import type { components } from "@/api/schema";
import { LottoBall } from "@/components/LottoBall";
import { OmrSheet } from "@/components/OmrSheet";
import { useAuth } from "@/lib/auth";
import { formatKrw } from "@/lib/format";
import {
  addLocalLedgerEntry,
  buildLocalPickEntry,
  makeClientEntryId,
  unitPriceForRound,
} from "@/lib/localLedger";

type PickStyle = NonNullable<components["schemas"]["PickGenerateRequest"]["style"]>;
type PickGame = components["schemas"]["PickGameResponse"];

const STYLE_OPTIONS: ReadonlyArray<{ id: PickStyle; label: string; desc: string }> = [
  { id: "balanced", label: "균형 추천", desc: "구간·홀짝 고르게" },
  { id: "high", label: "고번호(32~45)", desc: "생일 쏠림 회피" },
  { id: "random", label: "완전 랜덤", desc: "순수 무작위 추첨" },
];

interface PickTabProps {
  defaultRound: number;
  onGoToLedger: () => void;
}

export function PickTab({ defaultRound, onGoToLedger }: PickTabProps) {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const [style, setStyle] = useState<PickStyle>("balanced");
  const [count, setCount] = useState<number>(5);
  const [round, setRound] = useState<number>(defaultRound);
  const [games, setGames] = useState<PickGame[]>([]);
  const [selectedLabels, setSelectedLabels] = useState<string[]>([]);
  const [isPurchased, setIsPurchased] = useState<boolean>(true);
  const [memo, setMemo] = useState<string>("");
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [copiedLabel, setCopiedLabel] = useState<string | null>(null);
  const [omrOpen, setOmrOpen] = useState<boolean>(false);

  const generateMutation = useMutation({
    mutationFn: async (params: { style: PickStyle; count: number }) =>
      unwrap(await api.POST("/api/v1/picks/generate", { body: params })),
    onSuccess: (data) => {
      setRound(data.next_round);
      setGames(data.games);
      setSelectedLabels(data.games.map((g) => g.game_label));
      setSaveMessage(null);
      setSaveError(null);
    },
    onError: (err) => {
      setSaveError(err instanceof Error ? err.message : "번호를 불러오지 못했습니다.");
    },
  });

  const initializedRef = useRef(false);
  const { mutate: runGenerate } = generateMutation;

  const triggerGenerate = (nextStyle: PickStyle, nextCount: number) => {
    runGenerate({ style: nextStyle, count: nextCount });
  };

  useEffect(() => {
    if (initializedRef.current) return;
    initializedRef.current = true;
    runGenerate({ style: "balanced", count: 5 });
  }, [runGenerate]);

  const selectedGames = games.filter((g) => selectedLabels.includes(g.game_label));
  const estimatedCost = selectedGames.length * unitPriceForRound(round);

  const toggleGame = (label: string) => {
    setSelectedLabels((prev) =>
      prev.includes(label) ? prev.filter((item) => item !== label) : [...prev, label],
    );
    setSaveMessage(null);
  };

  const toggleAll = () => {
    if (selectedLabels.length === games.length) {
      setSelectedLabels([]);
    } else {
      setSelectedLabels(games.map((g) => g.game_label));
    }
  };

  const copyText = async (key: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedLabel(key);
      window.setTimeout(() => setCopiedLabel(null), 1500);
    } catch {
      // Clipboard unavailable in some browsers
    }
  };

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (selectedGames.length === 0) {
        throw new Error("저장할 게임을 1개 이상 선택해 주세요.");
      }
      const payloadGames = selectedGames.map((g) => ({
        numbers: g.numbers,
        purchase_type: "auto" as const,
      }));
      const cleanMemo = memo.trim() || null;

      if (user) {
        unwrap(
          await api.POST("/api/v1/ledger/entries", {
            body: {
              source: "pick",
              round,
              games: payloadGames,
              is_purchased: isPurchased,
              memo: cleanMemo,
              client_entry_id: makeClientEntryId(),
            },
          }),
        );
        return { count: payloadGames.length, round, target: "cloud" as const };
      }

      const localEntry = buildLocalPickEntry({
        round,
        games: payloadGames,
        isPurchased,
        memo: cleanMemo,
        source: "pick",
      });
      const res = addLocalLedgerEntry(localEntry);
      if (!res.ok) {
        throw new Error(res.reason ?? "가계부에 저장하지 못했습니다.");
      }
      return { count: payloadGames.length, round, target: "local" as const };
    },
    onSuccess: (res) => {
      if (res.target === "cloud") {
        void queryClient.invalidateQueries({ queryKey: ["ledger"] });
      }
      setSaveError(null);
      setSaveMessage(
        `제 ${res.round}회 ${res.count}게임이 ${isPurchased ? "구매 기록" : "관심 번호"}으로 가계부에 저장되었어요!`,
      );
      setMemo("");
    },
    onError: (err) => {
      setSaveMessage(null);
      setSaveError(err instanceof Error ? err.message : "가계부에 저장하지 못했습니다.");
    },
  });

  return (
    <div className="space-y-4">
      {/* Picker header & controls */}
      <section className="guna-card space-y-4 p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="inline-flex items-center gap-1.5 text-xs font-bold text-[var(--brand)]">
              <Dices className="h-3.5 w-3.5" aria-hidden="true" />제 {round}회 추천
            </p>
            <h1 className="mt-0.5 text-xl font-extrabold tracking-tight">
              뽑고, 바로 가계부에 담기
            </h1>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              번호를 따로 옮겨 적을 필요 없이 한 번에 가계부에 저장됩니다.
            </p>
          </div>
          <button
            type="button"
            onClick={() => triggerGenerate(style, count)}
            disabled={generateMutation.isPending}
            className="inline-flex h-10 shrink-0 items-center gap-1.5 rounded-xl bg-[var(--brand)] px-3.5 text-xs font-extrabold text-white disabled:opacity-60"
          >
            <RefreshCw
              className={clsx("h-3.5 w-3.5", generateMutation.isPending && "animate-spin")}
              aria-hidden="true"
            />
            <span>새 번호</span>
          </button>
        </div>

        {/* Style selector */}
        <div className="grid grid-cols-3 gap-2">
          {STYLE_OPTIONS.map((opt) => {
            const active = style === opt.id;
            return (
              <button
                key={opt.id}
                type="button"
                onClick={() => {
                  setStyle(opt.id);
                  triggerGenerate(opt.id, count);
                }}
                className={clsx(
                  "rounded-2xl border p-2.5 text-left transition-colors",
                  active
                    ? "border-[var(--brand)] bg-[var(--brand-soft)]"
                    : "border-[var(--border-default)] bg-[var(--bg-subtle)]",
                )}
              >
                <p
                  className={clsx(
                    "text-xs font-extrabold",
                    active ? "text-[var(--brand)]" : "text-[var(--text-primary)]",
                  )}
                >
                  {opt.label}
                </p>
                <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">{opt.desc}</p>
              </button>
            );
          })}
        </div>

        {/* Game count pills */}
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-bold text-[var(--text-secondary)]">게임 수</span>
          <div className="flex gap-1.5">
            {[1, 2, 3, 4, 5].map((n) => (
              <button
                key={n}
                type="button"
                onClick={() => {
                  setCount(n);
                  triggerGenerate(style, n);
                }}
                className={clsx(
                  "h-8 w-9 rounded-lg text-xs font-extrabold transition-colors",
                  count === n
                    ? "bg-[var(--text-primary)] text-[var(--bg-surface)]"
                    : "bg-[var(--bg-subtle)] text-[var(--text-secondary)]",
                )}
              >
                {n}
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* Generated games */}
      <section className="guna-card space-y-3 p-4 sm:p-5">
        <div className="flex items-center justify-between">
          <button
            type="button"
            onClick={toggleAll}
            className="inline-flex items-center gap-1.5 text-xs font-bold text-[var(--text-secondary)]"
          >
            <span
              className={clsx(
                "flex h-4 w-4 items-center justify-center rounded border",
                games.length > 0 && selectedLabels.length === games.length
                  ? "border-[var(--brand)] bg-[var(--brand)] text-white"
                  : "border-[var(--border-strong)]",
              )}
            >
              {games.length > 0 && selectedLabels.length === games.length && (
                <Check className="h-3 w-3" aria-hidden="true" />
              )}
            </span>
            <span>
              전체 선택 ({selectedLabels.length}/{games.length})
            </span>
          </button>

          {games.length > 0 && (
            <button
              type="button"
              onClick={() =>
                void copyText(
                  "all",
                  games.map((g) => `${g.game_label}: ${g.numbers.join(", ")}`).join("\n"),
                )
              }
              className="inline-flex items-center gap-1 rounded-lg bg-[var(--bg-subtle)] px-2.5 py-1 text-[11px] font-bold text-[var(--text-secondary)]"
            >
              {copiedLabel === "all" ? (
                <>
                  <Check className="h-3 w-3 text-[var(--success)]" aria-hidden="true" />
                  <span>복사됨</span>
                </>
              ) : (
                <>
                  <Copy className="h-3 w-3" aria-hidden="true" />
                  <span>전체 복사</span>
                </>
              )}
            </button>
          )}
        </div>

        <div className="space-y-2.5">
          {games.map((g) => {
            const selected = selectedLabels.includes(g.game_label);
            return (
              <div
                key={g.game_label}
                className={clsx(
                  "flex flex-col gap-2 rounded-2xl border p-3 transition-colors sm:flex-row sm:items-center sm:justify-between",
                  selected
                    ? "border-[var(--brand)]/50 bg-[var(--brand-soft)]/45"
                    : "border-[var(--border-default)] bg-[var(--bg-subtle)]/60 opacity-70",
                )}
              >
                <div className="flex items-center gap-2.5">
                  <button
                    type="button"
                    onClick={() => toggleGame(g.game_label)}
                    aria-label={`${g.game_label}게임 선택`}
                    aria-pressed={selected}
                    className={clsx(
                      "flex h-6 w-6 shrink-0 items-center justify-center rounded-lg border text-[11px] font-black transition-colors",
                      selected
                        ? "border-[var(--brand)] bg-[var(--brand)] text-white"
                        : "border-[var(--border-strong)] bg-[var(--bg-surface)] text-[var(--text-muted)]",
                    )}
                  >
                    {selected ? g.game_label : ""}
                  </button>
                  <div className="flex flex-wrap items-center gap-1.5">
                    {g.numbers.map((num) => (
                      <LottoBall key={num} number={num} size="md" />
                    ))}
                  </div>
                </div>

                <div className="flex items-center justify-between gap-2 pl-8 sm:pl-0">
                  <span className="text-[11px] font-medium text-[var(--text-muted)]">
                    고번호 {g.high_count} · 합계 {g.sum_value}
                  </span>
                  <button
                    type="button"
                    onClick={() => void copyText(g.game_label, g.numbers.join(", "))}
                    aria-label={`${g.game_label}게임 복사`}
                    className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-[var(--bg-surface)] text-[var(--text-muted)]"
                  >
                    {copiedLabel === g.game_label ? (
                      <Check className="h-3.5 w-3.5 text-[var(--success)]" aria-hidden="true" />
                    ) : (
                      <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* 1-tap Save to Ledger card */}
      <section className="guna-card space-y-3 p-5">
        <div className="grid grid-cols-2 gap-2">
          <button
            type="button"
            onClick={() => setIsPurchased(true)}
            className={clsx(
              "flex flex-col items-start rounded-2xl border p-3 text-left transition-colors",
              isPurchased
                ? "border-[var(--brand)] bg-[var(--brand-soft)]"
                : "border-[var(--border-default)] bg-[var(--bg-subtle)]",
            )}
          >
            <span className="inline-flex items-center gap-1.5 text-xs font-extrabold">
              <ShoppingBag className="h-3.5 w-3.5 text-[var(--brand)]" aria-hidden="true" />
              실제 구매로 기록
            </span>
            <span className="mt-1 text-[11px] text-[var(--text-muted)]">
              지출 {formatKrw(estimatedCost)} 반영
            </span>
          </button>

          <button
            type="button"
            onClick={() => setIsPurchased(false)}
            className={clsx(
              "flex flex-col items-start rounded-2xl border p-3 text-left transition-colors",
              !isPurchased
                ? "border-[var(--brand)] bg-[var(--brand-soft)]"
                : "border-[var(--border-default)] bg-[var(--bg-subtle)]",
            )}
          >
            <span className="inline-flex items-center gap-1.5 text-xs font-extrabold">
              <Bookmark className="h-3.5 w-3.5 text-[var(--brand)]" aria-hidden="true" />
              관심 번호로만 저장
            </span>
            <span className="mt-1 text-[11px] text-[var(--text-muted)]">
              지출 미포함 · 나중에 전환
            </span>
          </button>
        </div>

        <input
          type="text"
          value={memo}
          onChange={(e) => setMemo(e.target.value)}
          maxLength={120}
          placeholder="메모 (선택, 예: 출근길 역 앞 복권방)"
          aria-label="가계부 메모"
          className="guna-input"
        />

        {saveError && (
          <p className="rounded-xl bg-[var(--danger-soft)] px-3 py-2 text-xs font-bold text-[var(--danger)]">
            {saveError}
          </p>
        )}

        {saveMessage && (
          <div className="flex flex-col gap-2 rounded-2xl bg-[var(--success-soft)] p-3 sm:flex-row sm:items-center sm:justify-between">
            <span className="inline-flex items-center gap-1.5 text-xs font-bold text-[var(--success)]">
              <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
              {saveMessage}
            </span>
            <button
              type="button"
              onClick={onGoToLedger}
              className="inline-flex shrink-0 items-center justify-center gap-1 rounded-xl bg-[var(--success)] px-3 py-1.5 text-xs font-extrabold text-white"
            >
              <span>가계부에서 보기</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        )}

        <div className="flex flex-col gap-2 sm:flex-row">
          <button
            type="button"
            disabled={selectedGames.length === 0 || saveMutation.isPending}
            onClick={() => saveMutation.mutate()}
            className="inline-flex min-h-[48px] flex-1 items-center justify-center gap-2 rounded-2xl bg-[var(--brand)] px-5 text-sm font-extrabold text-white disabled:opacity-50"
          >
            <Bookmark className="h-4 w-4" aria-hidden="true" />
            <span>
              {saveMutation.isPending
                ? "저장 중..."
                : `선택한 ${selectedGames.length}게임 가계부에 바로 저장`}
            </span>
          </button>

          <button
            type="button"
            disabled={selectedGames.length === 0}
            onClick={() => setOmrOpen(true)}
            className="inline-flex min-h-[48px] items-center justify-center gap-1.5 rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-surface)] px-4 text-sm font-bold text-[var(--text-primary)] disabled:opacity-50"
          >
            <Table2 className="h-4 w-4" aria-hidden="true" />
            <span>OMR 보기</span>
          </button>
        </div>

        {!user && (
          <p className="text-center text-[11px] text-[var(--text-muted)]">
            비로그인 상태에서도 이 기기에 바로 저장되며, 로그인 시 한 번에 백업됩니다.
          </p>
        )}
      </section>

      <OmrSheet
        open={omrOpen}
        round={round}
        games={selectedGames.map((g) => ({ game_label: g.game_label, numbers: g.numbers }))}
        onClose={() => setOmrOpen(false)}
      />
    </div>
  );
}
