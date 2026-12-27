import { ApiProblemError, api, unwrap } from "@/api/client";
import { AdSlot } from "@/components/AdSlot";
import { LottoBall } from "@/components/LottoBall";
import { QrCameraScanner } from "@/components/QrCameraScanner";
import { Badge, ErrorBanner } from "@/components/UiPrimitives";
import { useAuth } from "@/lib/auth";
import { PURCHASE_TYPE_LABELS, formatCompactKrw, formatKrw } from "@/lib/format";
import {
  type LocalLedgerTicket,
  type TicketCheckResponse,
  toSyncPayload,
  type useLocalLedger,
} from "@/lib/localLedger";
import { computeDaysUntil } from "@/lib/schedule";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import {
  CheckCircle2,
  CloudUpload,
  Dices,
  PartyPopper,
  Plus,
  QrCode,
  ShieldCheck,
  Trash2,
  Wallet,
} from "lucide-react";
import { useState } from "react";

type SubMode = "scan" | "manual" | "ledger";
type StatusFilter = "all" | "won" | "pending" | "lost";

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

function TicketResultCard({
  result,
  source,
  memo,
  onMemoChange,
  onSave,
  saving,
  savedMessage,
}: {
  result: TicketCheckResponse;
  source: "qr" | "manual";
  memo: string;
  onMemoChange: (v: string) => void;
  onSave: () => void;
  saving: boolean;
  savedMessage: string | null;
}) {
  const dDay = computeDaysUntil(result.claim_deadline ?? null);
  const isWon = result.status === "won";
  const isPending = result.status === "pending";

  return (
    <div className="guna-card space-y-4 overflow-hidden p-4 sm:p-5">
      {/* Status Banner */}
      <div
        className={clsx(
          "rounded-2xl p-4",
          isWon
            ? "bg-gradient-to-r from-emerald-500/15 to-sky-500/15 border border-emerald-500/30"
            : isPending
              ? "bg-[var(--brand-soft)] border border-[var(--brand-border)]"
              : "bg-[var(--bg-subtle)] border border-[var(--border-default)]",
        )}
      >
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <div className="flex items-center gap-2">
              {isWon && (
                <PartyPopper
                  className="h-5 w-5 text-emerald-600 dark:text-emerald-400"
                  aria-hidden="true"
                />
              )}
              <h3 className="text-lg font-extrabold tracking-tight text-[var(--text-primary)]">
                {isWon
                  ? result.best_rank === 1
                    ? "1등 당첨! 전설이 됐구나!"
                    : `또 ${result.best_rank}등 됐구나!`
                  : isPending
                    ? "추첨 대기 중인 복권이에요"
                    : "이번엔 아쉽구나"}
              </h3>
            </div>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              제 {result.round}회 · {result.games.length}게임 ({formatKrw(result.total_cost_krw)})
              {result.drawn_on
                ? ` · ${result.drawn_on} 추첨`
                : ` · ${result.scheduled_draw_date} 예정`}
            </p>
          </div>
          {isWon && dDay !== null && (
            <Badge tone={dDay <= 30 ? "rose" : "amber"}>지급기한 D-{Math.max(0, dDay)}</Badge>
          )}
          {source === "qr" && <Badge tone="sky">QR 검증됨</Badge>}
        </div>

        {isWon && (
          <div className="mt-3 grid grid-cols-3 gap-2 rounded-xl bg-[var(--bg-surface)]/80 p-3 text-center">
            <div>
              <p className="text-[11px] text-[var(--text-muted)]">세전 당첨금</p>
              <p className="mt-0.5 font-mono text-xs font-bold text-[var(--text-primary)] tabular-nums sm:text-sm">
                {formatKrw(result.total_gross_prize_krw)}
              </p>
            </div>
            <div>
              <p className="text-[11px] text-[var(--text-muted)]">원천세금</p>
              <p className="mt-0.5 font-mono text-xs font-bold text-rose-600 dark:text-rose-400 tabular-nums sm:text-sm">
                -{formatKrw(result.total_tax_krw)}
              </p>
            </div>
            <div>
              <p className="text-[11px] text-[var(--text-muted)]">세후 실수령</p>
              <p className="mt-0.5 font-mono text-xs font-extrabold text-emerald-600 dark:text-emerald-400 tabular-nums sm:text-sm">
                {formatKrw(result.total_net_prize_krw)}
              </p>
            </div>
          </div>
        )}
      </div>

      {/* Winning numbers row */}
      {result.winning_numbers && (
        <div className="flex flex-wrap items-center gap-1.5 text-xs text-[var(--text-secondary)]">
          <span className="mr-1 font-semibold">당첨번호</span>
          {result.winning_numbers.map((n) => (
            <LottoBall key={n} number={n} size="xs" />
          ))}
          {result.bonus_number !== null && result.bonus_number !== undefined && (
            <>
              <span className="px-0.5 font-bold text-[var(--text-muted)]">+</span>
              <LottoBall number={result.bonus_number} size="xs" isBonus />
            </>
          )}
        </div>
      )}

      {/* Per-game breakdown */}
      <div className="space-y-2">
        {result.games.map((g) => {
          const matchedSet = new Set(g.matched_numbers);
          return (
            <div
              key={`${g.game_label}-${g.numbers.join("-")}`}
              className="guna-subtle flex flex-wrap items-center justify-between gap-2 px-3 py-2.5"
            >
              <div className="flex items-center gap-2">
                <span className="w-5 text-center font-mono text-xs font-bold text-[var(--text-muted)]">
                  {g.game_label}
                </span>
                <span className="rounded bg-[var(--bg-surface)] px-1.5 py-0.5 text-[10px] font-semibold text-[var(--text-secondary)]">
                  {PURCHASE_TYPE_LABELS[g.purchase_type] ?? g.purchase_type}
                </span>
                <div className="flex items-center gap-1">
                  {g.numbers.map((n) => (
                    <LottoBall
                      key={n}
                      number={n}
                      size="xs"
                      matched={matchedSet.has(n) || (g.bonus_matched && n === result.bonus_number)}
                      muted={
                        result.status !== "pending" &&
                        !matchedSet.has(n) &&
                        !(g.bonus_matched && n === result.bonus_number)
                      }
                    />
                  ))}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Badge tone={g.rank !== null && g.rank !== undefined ? "emerald" : "slate"}>
                  {g.result_label}
                </Badge>
                {g.net_prize_krw > 0 && (
                  <span className="font-mono text-xs font-bold text-emerald-600 dark:text-emerald-400 tabular-nums">
                    {formatKrw(g.net_prize_krw)}
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Save bar */}
      <div className="space-y-2.5 border-t border-[var(--border-default)] pt-3.5">
        <input
          type="text"
          maxLength={200}
          value={memo}
          onChange={(e) => onMemoChange(e.target.value)}
          placeholder="메모 (예: 강남역 명당, 생일 기념)"
          className="guna-input text-xs"
        />
        <button
          type="button"
          onClick={onSave}
          disabled={saving || Boolean(savedMessage)}
          className="guna-btn-primary h-11 w-full text-sm"
        >
          {savedMessage ? (
            <>
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
              {savedMessage}
            </>
          ) : saving ? (
            "저장 중..."
          ) : (
            <>
              <Wallet className="h-4 w-4" aria-hidden="true" />내 가계부에 저장하기
            </>
          )}
        </button>
      </div>
    </div>
  );
}

export function QrLedgerTab({
  initialMode = "scan",
  latestRound,
  localLedger,
}: {
  initialMode?: SubMode;
  latestRound: number | null;
  localLedger: ReturnType<typeof useLocalLedger>;
}) {
  const { user, refreshProfile, openAuthModal } = useAuth();
  const qc = useQueryClient();

  const [mode, setMode] = useState<SubMode>(initialMode);
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");

  // QR state
  const [qrInput, setQrInput] = useState("");
  const [qrResult, setQrResult] = useState<TicketCheckResponse | null>(null);
  const [qrLastPayload, setQrLastPayload] = useState<string>("");
  const [qrMemo, setQrMemo] = useState("");
  const [qrSavedMsg, setQrSavedMsg] = useState<string | null>(null);
  const [qrError, setQrError] = useState<unknown>(null);

  // Manual state
  const [manualRound, setManualRound] = useState<number>(latestRound ?? 1254);
  const [manualGames, setManualGames] = useState<number[][]>([[3, 12, 19, 27, 34, 42]]);
  const [pickerActiveGame, setPickerActiveGame] = useState(0);
  const [manualResult, setManualResult] = useState<TicketCheckResponse | null>(null);
  const [manualMemo, setManualMemo] = useState("");
  const [manualSavedMsg, setManualSavedMsg] = useState<string | null>(null);
  const [manualError, setManualError] = useState<unknown>(null);

  const [syncNotice, setSyncNotice] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);

  const serverSummaryQuery = useQuery({
    queryKey: ["ledger", "summary", user?.id],
    enabled: user !== null,
    queryFn: async () => unwrap(await api.GET("/api/v1/ledger/summary")),
  });

  const serverTicketsQuery = useQuery({
    queryKey: ["ledger", "tickets", user?.id, statusFilter],
    enabled: user !== null && mode === "ledger",
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/ledger/tickets", {
          params: {
            query: {
              status: statusFilter === "all" ? undefined : statusFilter,
              limit: 50,
            },
          },
        }),
      ),
  });

  const scanMutation = useMutation({
    mutationFn: async (payload: string) =>
      unwrap(await api.POST("/api/v1/tickets/scan-qr", { body: { qr_payload: payload } })),
    onSuccess: (data, payload) => {
      setQrError(null);
      setQrSavedMsg(null);
      setSaveError(null);
      setQrLastPayload(payload);
      setQrResult(data);
    },
    onError: (err) => {
      setQrError(err);
      setQrResult(null);
    },
  });

  const manualCheckMutation = useMutation({
    mutationFn: async () =>
      unwrap(
        await api.POST("/api/v1/tickets/check", {
          body: { round: manualRound, games: manualGames },
        }),
      ),
    onSuccess: (data) => {
      setManualError(null);
      setManualSavedMsg(null);
      setSaveError(null);
      setManualResult(data);
    },
    onError: (err) => {
      setManualError(err);
      setManualResult(null);
    },
  });

  const saveServerQrMutation = useMutation({
    mutationFn: async () =>
      unwrap(
        await api.POST("/api/v1/ledger/tickets/qr", {
          body: { qr_payload: qrLastPayload, memo: qrMemo || undefined },
        }),
      ),
    onSuccess: async (data) => {
      setSaveError(null);
      setQrSavedMsg(
        data.ticket.status === "won"
          ? `클라우드 저장 & ${data.badge.current_title_label} 배지 반영 완료`
          : "클라우드 가계부에 저장했어요",
      );
      await Promise.all([qc.invalidateQueries({ queryKey: ["ledger"] }), refreshProfile()]);
    },
    onError: (err) => {
      setSaveError(err instanceof ApiProblemError ? err.detail : "저장에 실패했습니다.");
    },
  });

  const saveServerManualMutation = useMutation({
    mutationFn: async () =>
      unwrap(
        await api.POST("/api/v1/ledger/tickets/manual", {
          body: { round: manualRound, games: manualGames, memo: manualMemo || undefined },
        }),
      ),
    onSuccess: async () => {
      setSaveError(null);
      setManualSavedMsg("클라우드 가계부에 저장했어요");
      await qc.invalidateQueries({ queryKey: ["ledger"] });
    },
    onError: (err) => {
      setSaveError(err instanceof ApiProblemError ? err.detail : "저장에 실패했습니다.");
    },
  });

  const syncMutation = useMutation({
    mutationFn: async () =>
      unwrap(
        await api.POST("/api/v1/ledger/sync", {
          body: { entries: toSyncPayload(localLedger.tickets) },
        }),
      ),
    onSuccess: async (data) => {
      const doneIds = data.results
        .filter((r) => r.status === "imported" || r.status === "skipped_duplicate")
        .map((r) => r.client_entry_id);
      if (doneIds.length > 0) {
        localLedger.clearTickets(doneIds);
      }
      setSyncNotice(
        `동기화 완료: 신규 ${data.imported_count}건 · 중복 건너뜀 ${data.skipped_duplicate_count}건 · 타계정 충돌 ${data.conflict_count}건 · 오류 ${data.invalid_count}건`,
      );
      await Promise.all([qc.invalidateQueries({ queryKey: ["ledger"] }), refreshProfile()]);
    },
    onError: (err) => {
      setSyncNotice(err instanceof ApiProblemError ? err.detail : "동기화에 실패했습니다.");
    },
  });

  const toggleClaimMutation = useMutation({
    mutationFn: async ({ id, nextClaimed }: { id: number; nextClaimed: boolean }) =>
      unwrap(
        await api.PATCH("/api/v1/ledger/tickets/{ticket_id}", {
          params: { path: { ticket_id: id } },
          body: { is_claimed: nextClaimed },
        }),
      ),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["ledger"] }),
  });

  const deleteServerMutation = useMutation({
    mutationFn: async (id: number) =>
      api.DELETE("/api/v1/ledger/tickets/{ticket_id}", {
        params: { path: { ticket_id: id } },
      }),
    onSuccess: async () => {
      await Promise.all([qc.invalidateQueries({ queryKey: ["ledger"] }), refreshProfile()]);
    },
  });

  function handleSaveQr() {
    if (!qrResult) return;
    if (user) {
      saveServerQrMutation.mutate();
      return;
    }
    const { duplicate } = localLedger.addQrTicket(qrLastPayload, qrResult, qrMemo);
    setQrSavedMsg(
      duplicate ? "이미 이 기기 가계부에 저장된 복권이에요" : "이 기기 가계부에 저장했어요",
    );
  }

  function handleSaveManual() {
    if (!manualResult) return;
    if (user) {
      saveServerManualMutation.mutate();
      return;
    }
    localLedger.addManualTicket(manualResult, manualMemo);
    setManualSavedMsg("이 기기 가계부에 저장했어요");
  }

  function toggleNumberInActiveGame(num: number) {
    setManualGames((prev) =>
      prev.map((game, idx) => {
        if (idx !== pickerActiveGame) return game;
        if (game.includes(num)) return game.filter((n) => n !== num);
        if (game.length >= 6) return game;
        return [...game, num].sort((a, b) => a - b);
      }),
    );
  }

  const activeSummary =
    user && serverSummaryQuery.data ? serverSummaryQuery.data : localLedger.summary;
  const filteredLocalTickets = localLedger.tickets.filter(
    (t) => statusFilter === "all" || t.status === statusFilter,
  );
  const badgeCount = user
    ? (serverSummaryQuery.data?.total_tickets ?? 0)
    : localLedger.tickets.length;

  return (
    <div className="space-y-4">
      {/* Segmented mode switch */}
      <div className="guna-card grid grid-cols-3 gap-1 p-1.5">
        {(
          [
            { id: "scan", label: "QR 스캔", icon: QrCode },
            { id: "manual", label: "수동 입력", icon: Dices },
            { id: "ledger", label: `가계부 (${badgeCount})`, icon: Wallet },
          ] as const
        ).map((tab) => {
          const Icon = tab.icon;
          const active = mode === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setMode(tab.id)}
              className={clsx(
                "flex h-10 items-center justify-center gap-1.5 rounded-xl text-xs font-bold transition-colors sm:text-sm",
                active
                  ? "bg-[var(--brand)] text-white shadow-xs"
                  : "text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]",
              )}
            >
              <Icon className="h-4 w-4" aria-hidden="true" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {saveError && (
        <div
          role="alert"
          className="rounded-2xl border border-rose-500/30 bg-[var(--danger-soft)] px-4 py-3 text-xs font-semibold text-rose-700 dark:text-rose-200"
        >
          {saveError}
        </div>
      )}

      {/* 1) QR SCAN MODE */}
      {mode === "scan" && (
        <div className="space-y-4">
          <section className="guna-card space-y-4 p-4 sm:p-5">
            <div>
              <h2 className="text-base font-extrabold text-[var(--text-primary)]">
                동행복권 QR 바로 확인
              </h2>
              <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
                종이 복권 상단 QR을 찍으면 당첨 여부, 세후 실수령액, 지급 기한 D-day까지 자동
                계산됩니다.
              </p>
            </div>

            <QrCameraScanner
              onDetected={(payload) => {
                setQrInput(payload);
                scanMutation.mutate(payload);
              }}
            />

            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!qrInput.trim()) return;
                scanMutation.mutate(qrInput.trim());
              }}
              className="flex flex-col gap-2 sm:flex-row"
            >
              <input
                type="text"
                value={qrInput}
                onChange={(e) => setQrInput(e.target.value)}
                placeholder="QR 주소 또는 v 파라미터 붙여넣기 (예: https://m.dhlottery.co.kr/?v=...)"
                className="guna-input flex-1 text-xs"
              />
              <button
                type="submit"
                disabled={scanMutation.isPending || !qrInput.trim()}
                className="guna-btn-primary h-10 shrink-0 px-5 text-sm"
              >
                {scanMutation.isPending ? "확인 중..." : "확인하기"}
              </button>
            </form>

            {/* Quick sample buttons for instant desktop exploration */}
            <div className="flex flex-wrap items-center gap-2 border-t border-[var(--border-default)] pt-3">
              <span className="text-[11px] font-semibold text-[var(--text-muted)]">빠른 체험</span>
              <button
                type="button"
                onClick={() => {
                  const sampleRound = String(latestRound ?? 1254).padStart(4, "0");
                  const sample = `https://m.dhlottery.co.kr/?v=${sampleRound}q010715223142m031219273444`;
                  setQrInput(sample);
                  scanMutation.mutate(sample);
                }}
                className="rounded-full border border-[var(--border-strong)] bg-[var(--bg-subtle)] px-3 py-1 text-[11px] font-semibold text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              >
                최신 회차 샘플
              </button>
              <button
                type="button"
                onClick={() => {
                  const nextRound = String((latestRound ?? 1254) + 1).padStart(4, "0");
                  const sample = `https://m.dhlottery.co.kr/?v=${nextRound}q041118253341`;
                  setQrInput(sample);
                  scanMutation.mutate(sample);
                }}
                className="rounded-full border border-[var(--border-strong)] bg-[var(--bg-subtle)] px-3 py-1 text-[11px] font-semibold text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              >
                추첨 대기 샘플
              </button>
            </div>
          </section>

          {qrError ? <ErrorBanner error={qrError} /> : null}
          {qrResult && (
            <>
              <TicketResultCard
                result={qrResult}
                source="qr"
                memo={qrMemo}
                onMemoChange={setQrMemo}
                onSave={handleSaveQr}
                saving={saveServerQrMutation.isPending}
                savedMessage={qrSavedMsg}
              />
              <AdSlot placement="qr_result" />
            </>
          )}
        </div>
      )}

      {/* 2) MANUAL CHECK MODE */}
      {mode === "manual" && (
        <div className="space-y-4">
          <section className="guna-card space-y-4 p-4 sm:p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-extrabold text-[var(--text-primary)]">
                  수동 번호 입력 채점
                </h2>
                <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
                  최대 5게임까지 직접 선택하거나 자동으로 채워 채점해 보세요. (배지 인증은 QR 전용)
                </p>
              </div>
              <div className="flex items-center gap-2">
                <label
                  htmlFor="manual-round"
                  className="text-xs font-semibold text-[var(--text-secondary)]"
                >
                  회차
                </label>
                <input
                  id="manual-round"
                  type="number"
                  min={1}
                  value={manualRound}
                  onChange={(e) => setManualRound(Math.max(1, Number(e.target.value) || 1))}
                  className="guna-input w-24 py-1.5 font-mono text-sm font-bold tabular-nums"
                />
              </div>
            </div>

            {/* Game tabs */}
            <div className="flex flex-wrap items-center gap-2">
              {manualGames.map((game, idx) => (
                <button
                  key={`game-${String.fromCharCode(65 + idx)}`}
                  type="button"
                  onClick={() => setPickerActiveGame(idx)}
                  className={clsx(
                    "rounded-xl border px-3 py-1.5 text-xs font-bold tabular-nums",
                    pickerActiveGame === idx
                      ? "border-[var(--brand)] bg-[var(--brand-soft)] text-[var(--brand)]"
                      : "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)]",
                  )}
                >
                  {String.fromCharCode(65 + idx)} ({game.length}/6)
                </button>
              ))}
              {manualGames.length < 5 && (
                <button
                  type="button"
                  onClick={() => {
                    setManualGames((prev) => [...prev, []]);
                    setPickerActiveGame(manualGames.length);
                  }}
                  className="inline-flex items-center gap-1 rounded-xl border border-dashed border-[var(--border-strong)] px-3 py-1.5 text-xs font-semibold text-[var(--text-secondary)]"
                >
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  게임 추가
                </button>
              )}
            </div>

            {/* 1..45 Number grid */}
            <div className="grid grid-cols-9 gap-1.5 sm:gap-2">
              {Array.from({ length: 45 }, (_, i) => i + 1).map((num) => {
                const selected = manualGames[pickerActiveGame]?.includes(num) ?? false;
                return (
                  <button
                    key={num}
                    type="button"
                    onClick={() => toggleNumberInActiveGame(num)}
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

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() =>
                  setManualGames((prev) =>
                    prev.map((g, i) => (i === pickerActiveGame ? randomSixSorted() : g)),
                  )
                }
                className="guna-btn-secondary h-10 px-4 text-xs"
              >
                <Dices className="h-4 w-4" aria-hidden="true" />
                자동 채우기
              </button>
              <button
                type="button"
                onClick={() =>
                  setManualGames((prev) => prev.map((g, i) => (i === pickerActiveGame ? [] : g)))
                }
                className="guna-btn-secondary h-10 px-4 text-xs"
              >
                비우기
              </button>
              {manualGames.length > 1 && (
                <button
                  type="button"
                  onClick={() => {
                    setManualGames((prev) => prev.filter((_, i) => i !== pickerActiveGame));
                    setPickerActiveGame(0);
                  }}
                  className="guna-btn-secondary h-10 px-4 text-xs text-rose-600 dark:text-rose-300"
                >
                  게임 삭제
                </button>
              )}
              <button
                type="button"
                disabled={manualCheckMutation.isPending || manualGames.some((g) => g.length !== 6)}
                onClick={() => manualCheckMutation.mutate()}
                className="guna-btn-primary ml-auto h-10 px-5 text-sm"
              >
                {manualCheckMutation.isPending ? "채점 중..." : "당첨 확인하기"}
              </button>
            </div>
          </section>

          {manualError ? <ErrorBanner error={manualError} /> : null}
          {manualResult && (
            <>
              <TicketResultCard
                result={manualResult}
                source="manual"
                memo={manualMemo}
                onMemoChange={setManualMemo}
                onSave={handleSaveManual}
                saving={saveServerManualMutation.isPending}
                savedMessage={manualSavedMsg}
              />
              <AdSlot placement="qr_result" />
            </>
          )}
        </div>
      )}

      {/* 3) LEDGER MODE */}
      {mode === "ledger" && (
        <div className="space-y-4">
          {/* Cloud backup / sync banner */}
          {!user && localLedger.tickets.length > 0 && (
            <div className="guna-card flex flex-wrap items-center justify-between gap-3 border-[var(--brand-border)] bg-[var(--brand-soft)] p-4">
              <div>
                <p className="text-sm font-bold text-[#1B64DA] dark:text-sky-200">
                  이 기기에 {localLedger.tickets.length}건이 임시 저장돼 있어요
                </p>
                <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
                  로그인하면 자동 클라우드 백업 & QR 당첨 인증 배지가 즉시 적립돼요.
                </p>
              </div>
              <button
                type="button"
                onClick={() =>
                  openAuthModal(`로컬 기록 ${localLedger.tickets.length}건을 안전하게 백업하세요.`)
                }
                className="guna-btn-primary h-10 px-4 text-xs"
              >
                <CloudUpload className="h-4 w-4" aria-hidden="true" />
                백업하고 배지 받기
              </button>
            </div>
          )}

          {user && localLedger.tickets.length > 0 && (
            <div className="guna-card flex flex-wrap items-center justify-between gap-3 border-emerald-500/30 bg-[var(--success-soft)] p-4">
              <div>
                <p className="text-sm font-bold text-emerald-700 dark:text-emerald-200">
                  동기화할 로컬 기록 {localLedger.tickets.length}건이 있어요
                </p>
                <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
                  중복 복권은 자동 제외되며 QR 당첨 기록은 배지에 바로 반영됩니다.
                </p>
              </div>
              <button
                type="button"
                disabled={syncMutation.isPending}
                onClick={() => syncMutation.mutate()}
                className="guna-btn-primary h-10 px-4 text-xs"
              >
                <CloudUpload className="h-4 w-4" aria-hidden="true" />
                {syncMutation.isPending ? "동기화 중..." : "원클릭 동기화"}
              </button>
            </div>
          )}

          {syncNotice && (
            <div className="guna-subtle px-4 py-3 text-xs font-semibold text-[var(--text-primary)]">
              {syncNotice}
            </div>
          )}

          {/* KPI strip */}
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            <div className="guna-card p-3.5">
              <p className="text-[11px] font-medium text-[var(--text-muted)]">누적 투자</p>
              <p className="mt-1 font-mono text-base font-extrabold text-[var(--text-primary)] tabular-nums">
                {formatCompactKrw(activeSummary.total_spent_krw)}
              </p>
            </div>
            <div className="guna-card p-3.5">
              <p className="text-[11px] font-medium text-[var(--text-muted)]">세후 당첨금</p>
              <p className="mt-1 font-mono text-base font-extrabold text-emerald-600 dark:text-emerald-400 tabular-nums">
                {formatCompactKrw(activeSummary.total_net_prize_krw)}
              </p>
            </div>
            <div className="guna-card p-3.5">
              <p className="text-[11px] font-medium text-[var(--text-muted)]">순수익 (ROI)</p>
              <p className="mt-1 font-mono text-base font-extrabold text-[var(--text-primary)] tabular-nums">
                {activeSummary.roi_pct > 0
                  ? `+${activeSummary.roi_pct.toFixed(1)}%`
                  : `${activeSummary.roi_pct.toFixed(1)}%`}
              </p>
            </div>
            <div className="guna-card p-3.5">
              <p className="text-[11px] font-medium text-[var(--text-muted)]">미수령 만료</p>
              <p className="mt-1 font-mono text-base font-extrabold text-amber-600 dark:text-amber-400 tabular-nums">
                {activeSummary.nearest_claim_d_day != null
                  ? `D-${Math.max(0, activeSummary.nearest_claim_d_day)}`
                  : "없음"}
              </p>
            </div>
          </div>

          {/* Filter pills */}
          <div className="flex flex-wrap gap-2">
            {(
              [
                { id: "all", label: "전체" },
                { id: "won", label: "당첨" },
                { id: "pending", label: "추첨 대기" },
                { id: "lost", label: "낙첨" },
              ] as const
            ).map((f) => (
              <button
                key={f.id}
                type="button"
                onClick={() => setStatusFilter(f.id)}
                className={clsx(
                  "rounded-full px-3.5 py-1.5 text-xs font-bold transition-colors",
                  statusFilter === f.id
                    ? "bg-[var(--text-primary)] text-[var(--bg-surface)]"
                    : "border border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)]",
                )}
              >
                {f.label}
              </button>
            ))}
          </div>

          {/* Tickets list */}
          {user ? (
            <div className="space-y-3">
              {serverTicketsQuery.isLoading ? (
                <div className="guna-card py-10 text-center text-xs text-[var(--text-muted)]">
                  가계부를 불러오는 중...
                </div>
              ) : (serverTicketsQuery.data?.items.length ?? 0) === 0 ? (
                <div className="guna-card py-12 text-center">
                  <p className="text-sm font-bold text-[var(--text-primary)]">
                    아직 기록된 복권이 없어요
                  </p>
                  <p className="mt-1 text-xs text-[var(--text-secondary)]">
                    QR 스캔 한 번이면 자동으로 가계부에 쌓입니다.
                  </p>
                </div>
              ) : (
                serverTicketsQuery.data?.items.map((item) => (
                  <LedgerTicketCard
                    key={item.id}
                    round={item.round}
                    source={item.source as "qr" | "manual"}
                    isQrVerified={item.is_qr_verified}
                    status={item.status}
                    bestRank={item.best_rank ?? null}
                    totalCostKrw={item.total_cost_krw}
                    totalNetPrizeKrw={item.total_net_prize_krw}
                    claimDDay={item.claim_d_day ?? null}
                    isClaimed={item.is_claimed}
                    memo={item.memo ?? null}
                    games={item.games}
                    onToggleClaim={() =>
                      toggleClaimMutation.mutate({ id: item.id, nextClaimed: !item.is_claimed })
                    }
                    onDelete={() => deleteServerMutation.mutate(item.id)}
                  />
                ))
              )}
            </div>
          ) : (
            <div className="space-y-3">
              {filteredLocalTickets.length === 0 ? (
                <div className="guna-card py-12 text-center">
                  <p className="text-sm font-bold text-[var(--text-primary)]">
                    저장된 복권이 아직 없어요
                  </p>
                  <p className="mt-1 text-xs text-[var(--text-secondary)]">
                    QR을 찍거나 수동으로 번호를 채점해 가계부를 시작해 보세요.
                  </p>
                </div>
              ) : (
                filteredLocalTickets.map((item: LocalLedgerTicket) => (
                  <LedgerTicketCard
                    key={item.client_entry_id}
                    round={item.round}
                    source={item.source}
                    isQrVerified={item.source === "qr"}
                    status={item.status}
                    bestRank={item.best_rank}
                    totalCostKrw={item.total_cost_krw}
                    totalNetPrizeKrw={item.total_net_prize_krw}
                    claimDDay={
                      item.status === "won" && !item.is_claimed
                        ? computeDaysUntil(item.claim_deadline)
                        : null
                    }
                    isClaimed={item.is_claimed}
                    memo={item.memo}
                    games={item.games}
                    onToggleClaim={() => localLedger.toggleClaimed(item.client_entry_id)}
                    onDelete={() => localLedger.removeTicket(item.client_entry_id)}
                  />
                ))
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function LedgerTicketCard({
  round,
  source,
  isQrVerified,
  status,
  bestRank,
  totalCostKrw,
  totalNetPrizeKrw,
  claimDDay,
  isClaimed,
  memo,
  games,
  onToggleClaim,
  onDelete,
}: {
  round: number;
  source: "qr" | "manual";
  isQrVerified: boolean;
  status: string;
  bestRank: number | null;
  totalCostKrw: number;
  totalNetPrizeKrw: number;
  claimDDay: number | null;
  isClaimed: boolean;
  memo: string | null;
  games: Array<{ game_label: string; purchase_type: string; numbers: number[] }>;
  onToggleClaim: () => void;
  onDelete: () => void;
}) {
  return (
    <article className="guna-card space-y-3 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-sm font-extrabold text-[var(--text-primary)] tabular-nums">
            제 {round}회
          </span>
          {isQrVerified ? (
            <Badge tone="sky">
              <ShieldCheck className="h-3 w-3" aria-hidden="true" />
              QR
            </Badge>
          ) : (
            <Badge tone="slate">{source === "manual" ? "수동" : "임시"}</Badge>
          )}
          {status === "won" && (
            <Badge tone="emerald">{bestRank ? `${bestRank}등 당첨` : "당첨"}</Badge>
          )}
          {status === "pending" && <Badge tone="amber">추첨 대기</Badge>}
          {status === "lost" && <Badge tone="slate">낙첨</Badge>}
          {claimDDay !== null && (
            <Badge tone={claimDDay <= 30 ? "rose" : "amber"}>D-{Math.max(0, claimDDay)}</Badge>
          )}
        </div>
        <button
          type="button"
          aria-label="기록 삭제"
          onClick={onDelete}
          className="rounded-lg p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg-subtle)] hover:text-rose-500"
        >
          <Trash2 className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <div className="space-y-1.5">
        {games.map((g) => (
          <div key={`${g.game_label}-${g.numbers.join("-")}`} className="flex items-center gap-2">
            <span className="w-4 font-mono text-[11px] font-bold text-[var(--text-muted)]">
              {g.game_label}
            </span>
            <div className="flex flex-wrap gap-1">
              {g.numbers.map((n) => (
                <LottoBall key={n} number={n} size="xs" />
              ))}
            </div>
          </div>
        ))}
      </div>

      {memo && <p className="text-xs text-[var(--text-secondary)]">메모: {memo}</p>}

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-default)] pt-2.5 text-xs">
        <div className="flex items-center gap-3 tabular-nums">
          <span className="text-[var(--text-muted)]">구매 {formatKrw(totalCostKrw)}</span>
          {status === "won" && (
            <span className="font-bold text-emerald-600 dark:text-emerald-400">
              실수령 {formatKrw(totalNetPrizeKrw)}
            </span>
          )}
        </div>
        {status === "won" && (
          <button
            type="button"
            onClick={onToggleClaim}
            className={clsx(
              "inline-flex items-center gap-1 rounded-full px-3 py-1 text-[11px] font-bold transition-colors",
              isClaimed
                ? "bg-[var(--success-soft)] text-emerald-700 dark:text-emerald-300"
                : "border border-[var(--border-strong)] bg-[var(--bg-subtle)] text-[var(--text-primary)]",
            )}
          >
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            {isClaimed ? "수령 완료" : "수령 체크"}
          </button>
        )}
      </div>
    </article>
  );
}
