import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import jsQR from "jsqr";
import {
  Bookmark,
  Camera,
  CheckCircle2,
  CloudUpload,
  Dices,
  ImageUp,
  Plus,
  QrCode,
  ShoppingBag,
  Table2,
  Trash2,
  X,
} from "lucide-react";
import { type ChangeEvent, useCallback, useEffect, useRef, useState } from "react";
import { api, unwrap } from "@/api/client";
import type { components } from "@/api/schema";
import { LottoBall } from "@/components/LottoBall";
import { type OmrGame, OmrSheet } from "@/components/OmrSheet";
import { useAuth } from "@/lib/auth";
import {
  daysUntil,
  formatCompactKrw,
  formatDateKr,
  formatKrw,
  purchaseTypeLabel,
  sourceLabel,
} from "@/lib/format";
import {
  addLocalLedgerEntry,
  buildLocalPickEntry,
  clearLocalLedger,
  type LocalLedgerEntry,
  loadLocalLedger,
  makeClientEntryId,
  removeLocalLedgerEntry,
  subscribeLocalLedger,
  summarizeLocalLedger,
  toSyncPayloads,
  updateLocalLedgerEntry,
} from "@/lib/localLedger";

type TicketCheckResult = components["schemas"]["TicketCheckResponse"];
type LedgerFilter = "all" | "won" | "pending" | "watch";

interface DisplayEntry {
  key: string;
  serverId: number | null;
  clientEntryId: string | null;
  round: number;
  source: "qr" | "pick" | "manual";
  isQrVerified: boolean;
  isPurchased: boolean;
  status: "pending" | "won" | "lost";
  drawnOn: string | null;
  scheduledDrawDate: string;
  claimDeadline: string | null;
  isClaimed: boolean;
  memo: string | null;
  totalCostKrw: number;
  totalNetPrizeKrw: number;
  bestRank: number | null;
  winningNumbers: number[] | null;
  bonusNumber: number | null;
  games: components["schemas"]["ScoredGameResponse"][];
}

interface LedgerTabProps {
  defaultRound: number;
  initialSubTab?: "list" | "scan";
  onGoToPick: () => void;
}

const ALL_NUMBERS = Array.from({ length: 45 }, (_, i) => i + 1);

function mapLocalToDisplay(item: LocalLedgerEntry): DisplayEntry {
  return {
    key: item.client_entry_id,
    serverId: null,
    clientEntryId: item.client_entry_id,
    round: item.round,
    source: item.source,
    isQrVerified: item.is_qr_verified,
    isPurchased: item.is_purchased,
    status: item.status,
    drawnOn: item.drawn_on,
    scheduledDrawDate: item.scheduled_draw_date,
    claimDeadline: item.claim_deadline,
    isClaimed: item.is_claimed,
    memo: item.memo,
    totalCostKrw: item.total_cost_krw,
    totalNetPrizeKrw: item.total_net_prize_krw,
    bestRank: item.best_rank,
    winningNumbers: item.winning_numbers,
    bonusNumber: item.bonus_number,
    games: item.games,
  };
}

function mapServerToDisplay(item: components["schemas"]["LedgerEntryResponse"]): DisplayEntry {
  return {
    key: `srv-${item.id}`,
    serverId: item.id,
    clientEntryId: null,
    round: item.round,
    source: item.source,
    isQrVerified: item.is_qr_verified,
    isPurchased: item.is_purchased,
    status: item.status,
    drawnOn: item.drawn_on ?? null,
    scheduledDrawDate: item.scheduled_draw_date,
    claimDeadline: item.claim_deadline ?? null,
    isClaimed: item.is_claimed,
    memo: item.memo ?? null,
    totalCostKrw: item.total_cost_krw,
    totalNetPrizeKrw: item.total_net_prize_krw,
    bestRank: item.best_rank ?? null,
    winningNumbers: item.winning_numbers ?? null,
    bonusNumber: item.bonus_number ?? null,
    games: item.games,
  };
}

export function LedgerTab({ defaultRound, initialSubTab = "list", onGoToPick }: LedgerTabProps) {
  const { user, openAuthSheet } = useAuth();
  const queryClient = useQueryClient();

  const [subTab, setSubTab] = useState<"list" | "scan">(initialSubTab);
  const [filter, setFilter] = useState<LedgerFilter>("all");
  const [localEntries, setLocalEntries] = useState<LocalLedgerEntry[]>(() => loadLocalLedger());
  const [scanMode, setScanMode] = useState<"qr" | "manual">("qr");

  // QR state
  const [qrInput, setQrInput] = useState("");
  const [qrError, setQrError] = useState<string | null>(null);
  const [checkResult, setCheckResult] = useState<TicketCheckResult | null>(null);
  const [resultSource, setResultSource] = useState<"qr" | "manual">("qr");
  const [lastQrPayload, setLastQrPayload] = useState<string | null>(null);
  const [saveFeedback, setSaveFeedback] = useState<string | null>(null);
  const [cameraActive, setCameraActive] = useState(false);

  // Manual state
  const [manualRound, setManualRound] = useState<string>(String(defaultRound));
  const [manualSelected, setManualSelected] = useState<number[]>([]);
  const [manualGames, setManualGames] = useState<Array<{ id: string; numbers: number[] }>>([]);

  // OMR modal
  const [omrState, setOmrState] = useState<{ open: boolean; round: number; games: OmrGame[] }>({
    open: false,
    round: defaultRound,
    games: [],
  });

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const rafRef = useRef<number | null>(null);

  useEffect(() => {
    setSubTab(initialSubTab);
  }, [initialSubTab]);

  useEffect(() => {
    return subscribeLocalLedger(() => {
      setLocalEntries(loadLocalLedger());
    });
  }, []);

  const stopCamera = useCallback(() => {
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    if (streamRef.current) {
      for (const track of streamRef.current.getTracks()) {
        track.stop();
      }
      streamRef.current = null;
    }
    setCameraActive(false);
  }, []);

  useEffect(() => {
    return () => stopCamera();
  }, [stopCamera]);

  const summaryQuery = useQuery({
    queryKey: ["ledger", "summary", user?.id],
    enabled: Boolean(user),
    queryFn: async () => unwrap(await api.GET("/api/v1/ledger/summary")),
  });

  const entriesQuery = useQuery({
    queryKey: ["ledger", "entries", user?.id, filter],
    enabled: Boolean(user),
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/ledger/entries", { params: { query: { filter } } })),
  });

  const summary = user ? summaryQuery.data : summarizeLocalLedger(localEntries);

  const visibleEntries: DisplayEntry[] = user
    ? (entriesQuery.data ?? []).map(mapServerToDisplay)
    : localEntries
        .filter((item) => {
          if (filter === "won") return item.status === "won";
          if (filter === "pending") return item.status === "pending";
          if (filter === "watch") return !item.is_purchased;
          return true;
        })
        .map(mapLocalToDisplay);

  const scanMutation = useMutation({
    mutationFn: async (payload: string) =>
      unwrap(await api.POST("/api/v1/tickets/scan-qr", { body: { payload } })),
    onSuccess: (data, payload) => {
      setQrError(null);
      setSaveFeedback(null);
      setResultSource("qr");
      setLastQrPayload(payload);
      setCheckResult(data);
    },
    onError: (err) => {
      setCheckResult(null);
      setQrError(err instanceof Error ? err.message : "QR 코드를 읽지 못했습니다.");
    },
  });

  const manualCheckMutation = useMutation({
    mutationFn: async () => {
      const roundNo = Number.parseInt(manualRound, 10);
      if (!Number.isFinite(roundNo) || roundNo < 1) {
        throw new Error("올바른 회차 번호를 입력해 주세요.");
      }
      const gamesToCheck =
        manualGames.length > 0
          ? manualGames.map((g) => g.numbers)
          : manualSelected.length === 6
            ? [manualSelected]
            : [];
      if (gamesToCheck.length === 0) {
        throw new Error("6개 번호를 선택해 주세요.");
      }
      return unwrap(
        await api.POST("/api/v1/tickets/check", {
          body: {
            round: roundNo,
            games: gamesToCheck.map((nums) => ({
              numbers: nums,
              purchase_type: "manual" as const,
            })),
          },
        }),
      );
    },
    onSuccess: (data) => {
      setQrError(null);
      setSaveFeedback(null);
      setResultSource("manual");
      setLastQrPayload(null);
      setCheckResult(data);
    },
    onError: (err) => {
      setCheckResult(null);
      setQrError(err instanceof Error ? err.message : "당첨 확인에 실패했습니다.");
    },
  });

  const saveResultMutation = useMutation({
    mutationFn: async () => {
      if (!checkResult) throw new Error("먼저 복권을 확인해 주세요.");
      if (user) {
        if (resultSource === "qr" && lastQrPayload) {
          unwrap(
            await api.POST("/api/v1/ledger/entries", {
              body: {
                source: "qr",
                qr_payload: lastQrPayload,
                is_purchased: true,
                client_entry_id: makeClientEntryId(),
              },
            }),
          );
        } else {
          unwrap(
            await api.POST("/api/v1/ledger/entries", {
              body: {
                source: "manual",
                round: checkResult.round,
                games: checkResult.games.map((g) => ({
                  numbers: g.numbers,
                  purchase_type: g.purchase_type,
                })),
                is_purchased: true,
                client_entry_id: makeClientEntryId(),
              },
            }),
          );
        }
        return "cloud" as const;
      }

      const localEntry: LocalLedgerEntry = {
        client_entry_id: makeClientEntryId(),
        round: checkResult.round,
        source: resultSource,
        qr_payload: resultSource === "qr" ? lastQrPayload : null,
        ticket_fingerprint: checkResult.ticket_fingerprint ?? null,
        is_qr_verified: resultSource === "qr",
        is_purchased: true,
        status: checkResult.status,
        drawn_on: checkResult.drawn_on ?? null,
        scheduled_draw_date: checkResult.scheduled_draw_date,
        claim_deadline: checkResult.claim_deadline ?? null,
        is_claimed: false,
        memo: null,
        game_count: checkResult.games.length,
        total_cost_krw: checkResult.total_cost_krw,
        total_gross_prize_krw: checkResult.total_gross_prize_krw,
        total_tax_krw: checkResult.total_tax_krw,
        total_net_prize_krw: checkResult.total_net_prize_krw,
        best_rank: checkResult.best_rank ?? null,
        win_count: checkResult.win_count,
        winning_numbers: checkResult.winning_numbers ?? null,
        bonus_number: checkResult.bonus_number ?? null,
        games: checkResult.games,
        created_at: new Date().toISOString(),
      };
      const added = addLocalLedgerEntry(localEntry);
      if (!added.ok) throw new Error(added.reason ?? "이미 저장된 복권입니다.");
      return "local" as const;
    },
    onSuccess: (target) => {
      if (target === "cloud") {
        void queryClient.invalidateQueries({ queryKey: ["ledger"] });
      }
      setQrError(null);
      setSaveFeedback("가계부에 저장되었습니다!");
    },
    onError: (err) => {
      setSaveFeedback(null);
      setQrError(err instanceof Error ? err.message : "저장하지 못했습니다.");
    },
  });

  const syncMutation = useMutation({
    mutationFn: async () =>
      unwrap(
        await api.POST("/api/v1/ledger/sync", {
          body: { entries: toSyncPayloads(localEntries) },
        }),
      ),
    onSuccess: (res) => {
      clearLocalLedger();
      void queryClient.invalidateQueries({ queryKey: ["ledger"] });
      setSaveFeedback(`기기 기록 ${res.imported}건을 내 계정에 동기화했습니다.`);
    },
    onError: (err) => {
      setQrError(err instanceof Error ? err.message : "동기화에 실패했습니다.");
    },
  });

  const patchMutation = useMutation({
    mutationFn: async (params: {
      entry: DisplayEntry;
      isPurchased?: boolean;
      isClaimed?: boolean;
    }) => {
      if (params.entry.serverId !== null) {
        unwrap(
          await api.PATCH("/api/v1/ledger/entries/{entry_id}", {
            params: { path: { entry_id: params.entry.serverId } },
            body: {
              is_purchased: params.isPurchased,
              is_claimed: params.isClaimed,
            },
          }),
        );
        return;
      }
      if (params.entry.clientEntryId) {
        const patch: Partial<Pick<LocalLedgerEntry, "is_purchased" | "is_claimed">> = {};
        if (params.isPurchased !== undefined) patch.is_purchased = params.isPurchased;
        if (params.isClaimed !== undefined) patch.is_claimed = params.isClaimed;
        updateLocalLedgerEntry(params.entry.clientEntryId, patch);
      }
    },
    onSuccess: () => {
      if (user) void queryClient.invalidateQueries({ queryKey: ["ledger"] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: async (entry: DisplayEntry) => {
      if (entry.serverId !== null) {
        await api.DELETE("/api/v1/ledger/entries/{entry_id}", {
          params: { path: { entry_id: entry.serverId } },
        });
        return;
      }
      if (entry.clientEntryId) {
        removeLocalLedgerEntry(entry.clientEntryId);
      }
    },
    onSuccess: () => {
      if (user) void queryClient.invalidateQueries({ queryKey: ["ledger"] });
    },
  });

  const startCamera = async () => {
    setQrError(null);
    if (!navigator.mediaDevices?.getUserMedia) {
      setQrError(
        "이 기기에서는 카메라 스캔을 지원하지 않습니다. 사진 선택 또는 붙여넣기를 이용해 주세요.",
      );
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" } },
      });
      streamRef.current = stream;
      setCameraActive(true);
      window.setTimeout(() => {
        const video = videoRef.current;
        if (!video) return;
        video.srcObject = stream;
        void video.play();
        const canvas = document.createElement("canvas");
        const ctx = canvas.getContext("2d");

        const scanFrame = () => {
          if (!streamRef.current || !videoRef.current) return;
          if (video.readyState === video.HAVE_ENOUGH_DATA && ctx) {
            canvas.width = video.videoWidth;
            canvas.height = video.videoHeight;
            ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
            const img = ctx.getImageData(0, 0, canvas.width, canvas.height);
            const decoded = jsQR(img.data, img.width, img.height);
            if (decoded?.data) {
              stopCamera();
              setQrInput(decoded.data);
              scanMutation.mutate(decoded.data);
              return;
            }
          }
          rafRef.current = requestAnimationFrame(scanFrame);
        };
        rafRef.current = requestAnimationFrame(scanFrame);
      }, 100);
    } catch {
      setQrError("카메라 권한을 허용하거나 사진 선택으로 QR을 읽어주세요.");
    }
  };

  const handleImageUpload = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setQrError(null);
    const reader = new FileReader();
    reader.onload = () => {
      const img = new Image();
      img.onload = () => {
        const canvas = document.createElement("canvas");
        canvas.width = img.width;
        canvas.height = img.height;
        const ctx = canvas.getContext("2d");
        if (!ctx) return;
        ctx.drawImage(img, 0, 0);
        const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
        const decoded = jsQR(imageData.data, imageData.width, imageData.height);
        if (!decoded?.data) {
          setQrError(
            "사진에서 QR 코드를 찾지 못했습니다. 정면으로 밝게 찍힌 사진을 선택해 주세요.",
          );
          return;
        }
        setQrInput(decoded.data);
        scanMutation.mutate(decoded.data);
      };
      img.src = String(reader.result);
    };
    reader.readAsDataURL(file);
  };

  const toggleManualNumber = (num: number) => {
    setManualSelected((prev) => {
      if (prev.includes(num)) return prev.filter((n) => n !== num);
      if (prev.length >= 6) return prev;
      return [...prev, num].sort((a, b) => a - b);
    });
  };

  const addManualGame = () => {
    if (manualSelected.length !== 6 || manualGames.length >= 5) return;
    setManualGames((prev) => [...prev, { id: makeClientEntryId(), numbers: manualSelected }]);
    setManualSelected([]);
  };

  const quickSaveManualPick = () => {
    const gamesToSave =
      manualGames.length > 0
        ? manualGames.map((g) => g.numbers)
        : manualSelected.length === 6
          ? [manualSelected]
          : [];
    const roundNo = Number.parseInt(manualRound, 10);
    if (gamesToSave.length === 0 || !Number.isFinite(roundNo)) return;
    const entry = buildLocalPickEntry({
      round: roundNo,
      games: gamesToSave.map((nums) => ({ numbers: nums, purchase_type: "manual" })),
      isPurchased: true,
      memo: null,
      source: "manual",
    });
    if (!user) {
      addLocalLedgerEntry(entry);
      setSaveFeedback("가계부에 저장되었습니다!");
      return;
    }
    void api
      .POST("/api/v1/ledger/entries", {
        body: {
          source: "manual",
          round: roundNo,
          games: gamesToSave.map((nums) => ({
            numbers: nums,
            purchase_type: "manual" as const,
          })),
          is_purchased: true,
          client_entry_id: makeClientEntryId(),
        },
      })
      .then((res) => {
        unwrap(res);
        void queryClient.invalidateQueries({ queryKey: ["ledger"] });
        setSaveFeedback("가계부에 저장되었습니다!");
      });
  };

  return (
    <div className="space-y-4">
      {/* Top 2-way switch */}
      <div className="grid grid-cols-2 gap-1.5 rounded-2xl bg-[var(--bg-subtle)] p-1">
        <button
          type="button"
          onClick={() => {
            stopCamera();
            setSubTab("list");
          }}
          className={clsx(
            "min-h-[42px] rounded-xl text-sm font-extrabold transition-colors",
            subTab === "list"
              ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
              : "text-[var(--text-secondary)]",
          )}
        >
          내 가계부
        </button>
        <button
          type="button"
          onClick={() => setSubTab("scan")}
          className={clsx(
            "min-h-[42px] rounded-xl text-sm font-extrabold transition-colors",
            subTab === "scan"
              ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
              : "text-[var(--text-secondary)]",
          )}
        >
          QR · 수동 확인
        </button>
      </div>

      {subTab === "list" && (
        <>
          {/* Sync / Guest banner */}
          {!user ? (
            <div className="flex items-center justify-between gap-3 rounded-2xl border border-[var(--border-default)] bg-[var(--bg-surface)] px-4 py-3">
              <p className="text-xs text-[var(--text-secondary)]">
                이 기기에 바로 저장 중입니다. 로그인하면 클라우드에 안전하게 백업됩니다.
              </p>
              <button
                type="button"
                onClick={() => openAuthSheet("로그인하면 기기 기록을 계정에 백업할 수 있어요.")}
                className="shrink-0 rounded-xl bg-[var(--brand-soft)] px-3 py-1.5 text-xs font-extrabold text-[var(--brand)]"
              >
                백업하기
              </button>
            </div>
          ) : localEntries.length > 0 ? (
            <div className="flex items-center justify-between gap-3 rounded-2xl border border-[var(--brand)]/40 bg-[var(--brand-soft)] px-4 py-3">
              <span className="inline-flex items-center gap-1.5 text-xs font-bold text-[var(--brand)]">
                <CloudUpload className="h-4 w-4 shrink-0" aria-hidden="true" />
                기기 기록 {localEntries.length}건을 계정에 옮길까요?
              </span>
              <button
                type="button"
                disabled={syncMutation.isPending}
                onClick={() => syncMutation.mutate()}
                className="shrink-0 rounded-xl bg-[var(--brand)] px-3 py-1.5 text-xs font-extrabold text-white"
              >
                {syncMutation.isPending ? "옮기는 중" : "동기화"}
              </button>
            </div>
          ) : null}

          {saveFeedback && (
            <div className="flex items-center justify-between rounded-2xl bg-[var(--success-soft)] px-4 py-2.5 text-xs font-bold text-[var(--success)]">
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                {saveFeedback}
              </span>
              <button type="button" onClick={() => setSaveFeedback(null)} aria-label="알림 닫기">
                <X className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          )}

          {/* KPI strip */}
          <section className="guna-card space-y-3 p-4 sm:p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-extrabold">구매 현황 요약</h2>
              {(summary?.watch_entries ?? 0) > 0 && (
                <span className="rounded-full bg-[var(--brand-soft)] px-2.5 py-0.5 text-[11px] font-bold text-[var(--brand)]">
                  관심 번호 {summary?.watch_entries}건
                </span>
              )}
            </div>
            <div className="grid grid-cols-3 gap-2">
              <div className="rounded-xl bg-[var(--bg-subtle)] p-3">
                <p className="text-[11px] text-[var(--text-muted)]">총 구매액</p>
                <p className="mt-1 text-sm font-extrabold tabular-nums">
                  {formatCompactKrw(summary?.total_cost_krw ?? 0)}
                </p>
              </div>
              <div className="rounded-xl bg-[var(--bg-subtle)] p-3">
                <p className="text-[11px] text-[var(--text-muted)]">세후 당첨금</p>
                <p className="mt-1 text-sm font-extrabold text-[var(--success)] tabular-nums">
                  {formatCompactKrw(summary?.total_net_prize_krw ?? 0)}
                </p>
              </div>
              <div className="rounded-xl bg-[var(--bg-subtle)] p-3">
                <p className="text-[11px] text-[var(--text-muted)]">수익률</p>
                <p
                  className={clsx(
                    "mt-1 text-sm font-extrabold tabular-nums",
                    (summary?.roi_percent ?? 0) > 0
                      ? "text-[var(--success)]"
                      : (summary?.roi_percent ?? 0) < 0
                        ? "text-[var(--danger)]"
                        : "text-[var(--text-primary)]",
                  )}
                >
                  {(summary?.roi_percent ?? 0).toFixed(1)}%
                </p>
              </div>
            </div>
          </section>

          {/* Filter pills */}
          <div className="flex gap-1.5 overflow-x-auto pb-1">
            {(
              [
                { id: "all", label: "전체" },
                { id: "won", label: "당첨" },
                { id: "pending", label: "추첨 대기" },
                { id: "watch", label: "관심 번호" },
              ] as const
            ).map((f) => (
              <button
                key={f.id}
                type="button"
                onClick={() => setFilter(f.id)}
                className={clsx(
                  "shrink-0 rounded-full px-3.5 py-1.5 text-xs font-bold transition-colors",
                  filter === f.id
                    ? "bg-[var(--text-primary)] text-[var(--bg-surface)]"
                    : "bg-[var(--bg-surface)] text-[var(--text-secondary)] border border-[var(--border-default)]",
                )}
              >
                {f.label}
              </button>
            ))}
          </div>

          {/* Entries list */}
          {visibleEntries.length === 0 ? (
            <section className="guna-card space-y-3 p-6 text-center">
              <QrCode className="mx-auto h-8 w-8 text-[var(--text-muted)]" aria-hidden="true" />
              <p className="text-sm font-extrabold">저장된 번호가 아직 없습니다</p>
              <p className="text-xs text-[var(--text-secondary)]">
                번호 뽑기에서 1탭으로 담거나 종이 복권 QR을 찍어보세요.
              </p>
              <div className="flex justify-center gap-2 pt-1">
                <button
                  type="button"
                  onClick={onGoToPick}
                  className="inline-flex h-10 items-center gap-1.5 rounded-xl bg-[var(--brand)] px-4 text-xs font-extrabold text-white"
                >
                  <Dices className="h-4 w-4" aria-hidden="true" />
                  <span>번호 뽑기</span>
                </button>
                <button
                  type="button"
                  onClick={() => setSubTab("scan")}
                  className="inline-flex h-10 items-center gap-1.5 rounded-xl border border-[var(--border-strong)] bg-[var(--bg-surface)] px-4 text-xs font-bold"
                >
                  <QrCode className="h-4 w-4" aria-hidden="true" />
                  <span>QR 스캔</span>
                </button>
              </div>
            </section>
          ) : (
            <div className="space-y-3">
              {visibleEntries.map((entry) => {
                const winSet = new Set(entry.winningNumbers ?? []);
                const claimDays = entry.claimDeadline ? daysUntil(entry.claimDeadline) : null;
                return (
                  <article key={entry.key} className="guna-card space-y-3 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-sm font-extrabold">제 {entry.round}회</span>
                        <span className="rounded-md bg-[var(--bg-subtle)] px-2 py-0.5 text-[11px] font-bold text-[var(--text-secondary)]">
                          {sourceLabel(entry.source)}
                        </span>
                        {!entry.isPurchased && (
                          <span className="inline-flex items-center gap-1 rounded-md bg-[var(--brand-soft)] px-2 py-0.5 text-[11px] font-bold text-[var(--brand)]">
                            <Bookmark className="h-3 w-3" aria-hidden="true" />
                            관심 번호
                          </span>
                        )}
                      </div>

                      <span
                        className={clsx(
                          "rounded-full px-2.5 py-0.5 text-[11px] font-extrabold",
                          entry.status === "won"
                            ? "bg-[var(--success-soft)] text-[var(--success)]"
                            : entry.status === "pending"
                              ? "bg-[var(--brand-soft)] text-[var(--brand)]"
                              : "bg-[var(--bg-subtle)] text-[var(--text-muted)]",
                        )}
                      >
                        {entry.status === "won"
                          ? `${entry.bestRank}등 당첨 · ${formatKrw(entry.totalNetPrizeKrw)}`
                          : entry.status === "pending"
                            ? `추첨 대기 (${formatDateKr(entry.scheduledDrawDate)})`
                            : "낙첨"}
                      </span>
                    </div>

                    <div className="space-y-2">
                      {entry.games.map((g) => (
                        <div key={g.game_label} className="flex items-center gap-2">
                          <span className="w-4 text-xs font-black text-[var(--text-muted)]">
                            {g.game_label}
                          </span>
                          <div className="flex flex-wrap items-center gap-1.5">
                            {g.numbers.map((num) => (
                              <LottoBall
                                key={num}
                                number={num}
                                size="sm"
                                matched={entry.status !== "pending" && winSet.has(num)}
                                bonus={entry.status !== "pending" && entry.bonusNumber === num}
                                dimmed={
                                  entry.status !== "pending" &&
                                  !winSet.has(num) &&
                                  entry.bonusNumber !== num
                                }
                              />
                            ))}
                          </div>
                          <span className="ml-auto hidden text-[11px] font-medium text-[var(--text-muted)] sm:inline">
                            {purchaseTypeLabel(g.purchase_type)}
                          </span>
                        </div>
                      ))}
                    </div>

                    {entry.memo && (
                      <p className="rounded-lg bg-[var(--bg-subtle)] px-2.5 py-1.5 text-xs text-[var(--text-secondary)]">
                        {entry.memo}
                      </p>
                    )}

                    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-default)] pt-2.5">
                      <span className="text-[11px] text-[var(--text-muted)]">
                        {entry.isPurchased ? formatKrw(entry.totalCostKrw) : "지출 미포함"}
                        {claimDays !== null && entry.status === "won" && !entry.isClaimed && (
                          <span className="ml-2 font-bold text-[var(--danger)]">
                            수령 D-{Math.max(0, claimDays)}
                          </span>
                        )}
                      </span>

                      <div className="flex items-center gap-1.5">
                        {!entry.isPurchased && (
                          <button
                            type="button"
                            onClick={() => patchMutation.mutate({ entry, isPurchased: true })}
                            className="inline-flex h-8 items-center gap-1 rounded-lg bg-[var(--brand)] px-2.5 text-[11px] font-bold text-white"
                          >
                            <ShoppingBag className="h-3 w-3" aria-hidden="true" />
                            <span>구매 완료</span>
                          </button>
                        )}
                        {entry.status === "won" && (
                          <button
                            type="button"
                            onClick={() =>
                              patchMutation.mutate({ entry, isClaimed: !entry.isClaimed })
                            }
                            className={clsx(
                              "inline-flex h-8 items-center gap-1 rounded-lg px-2.5 text-[11px] font-bold",
                              entry.isClaimed
                                ? "bg-[var(--success-soft)] text-[var(--success)]"
                                : "bg-[var(--bg-subtle)] text-[var(--text-secondary)]",
                            )}
                          >
                            <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                            <span>{entry.isClaimed ? "수령 완료" : "수령 표시"}</span>
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() =>
                            setOmrState({
                              open: true,
                              round: entry.round,
                              games: entry.games.map((g) => ({
                                game_label: g.game_label,
                                numbers: g.numbers,
                              })),
                            })
                          }
                          className="inline-flex h-8 items-center gap-1 rounded-lg bg-[var(--bg-subtle)] px-2.5 text-[11px] font-bold text-[var(--text-secondary)]"
                        >
                          <Table2 className="h-3 w-3" aria-hidden="true" />
                          <span>OMR</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => deleteMutation.mutate(entry)}
                          aria-label="기록 삭제"
                          className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--bg-subtle)] text-[var(--text-muted)] hover:text-[var(--danger)]"
                        >
                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </>
      )}

      {subTab === "scan" && (
        <section className="guna-card space-y-4 p-5">
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => {
                setScanMode("qr");
                setQrError(null);
              }}
              className={clsx(
                "flex-1 rounded-xl py-2 text-xs font-extrabold",
                scanMode === "qr"
                  ? "bg-[var(--brand-soft)] text-[var(--brand)]"
                  : "bg-[var(--bg-subtle)] text-[var(--text-secondary)]",
              )}
            >
              QR 스캔 · 붙여넣기
            </button>
            <button
              type="button"
              onClick={() => {
                stopCamera();
                setScanMode("manual");
                setQrError(null);
              }}
              className={clsx(
                "flex-1 rounded-xl py-2 text-xs font-extrabold",
                scanMode === "manual"
                  ? "bg-[var(--brand-soft)] text-[var(--brand)]"
                  : "bg-[var(--bg-subtle)] text-[var(--text-secondary)]",
              )}
            >
              직접 번호 입력
            </button>
          </div>

          {scanMode === "qr" ? (
            <div className="space-y-3">
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => (cameraActive ? stopCamera() : void startCamera())}
                  className={clsx(
                    "inline-flex min-h-[46px] items-center justify-center gap-1.5 rounded-2xl text-xs font-extrabold",
                    cameraActive ? "bg-[var(--danger)] text-white" : "bg-[var(--brand)] text-white",
                  )}
                >
                  <Camera className="h-4 w-4" aria-hidden="true" />
                  <span>{cameraActive ? "카메라 중지" : "카메라 스캔"}</span>
                </button>

                <label className="inline-flex min-h-[46px] cursor-pointer items-center justify-center gap-1.5 rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-surface)] text-xs font-bold">
                  <ImageUp className="h-4 w-4" aria-hidden="true" />
                  <span>사진에서 읽기</span>
                  <input
                    type="file"
                    accept="image/*"
                    onChange={handleImageUpload}
                    className="sr-only"
                  />
                </label>
              </div>

              {cameraActive && (
                <div className="overflow-hidden rounded-2xl bg-black">
                  <video ref={videoRef} playsInline muted className="h-64 w-full object-cover" />
                </div>
              )}

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  scanMutation.mutate(qrInput);
                }}
                className="flex gap-2"
              >
                <input
                  type="text"
                  value={qrInput}
                  onChange={(e) => setQrInput(e.target.value)}
                  placeholder="동행복권 QR 링크 또는 v 코드 붙여넣기"
                  aria-label="QR 링크 입력"
                  className="guna-input flex-1"
                />
                <button
                  type="submit"
                  disabled={!qrInput.trim() || scanMutation.isPending}
                  className="shrink-0 rounded-2xl bg-[var(--text-primary)] px-4 text-xs font-extrabold text-[var(--bg-surface)] disabled:opacity-50"
                >
                  확인
                </button>
              </form>
            </div>
          ) : (
            <div className="space-y-3">
              <div className="flex items-center gap-2">
                <label htmlFor="manual-round" className="shrink-0 text-xs font-bold">
                  회차
                </label>
                <input
                  id="manual-round"
                  type="number"
                  min={1}
                  max={99999}
                  value={manualRound}
                  onChange={(e) => setManualRound(e.target.value)}
                  className="guna-input w-28"
                />
                <span className="ml-auto text-xs font-bold text-[var(--text-secondary)]">
                  선택 {manualSelected.length}/6
                </span>
              </div>

              <div className="grid grid-cols-7 gap-1.5 sm:grid-cols-9">
                {ALL_NUMBERS.map((num) => {
                  const picked = manualSelected.includes(num);
                  return (
                    <button
                      key={num}
                      type="button"
                      onClick={() => toggleManualNumber(num)}
                      className={clsx(
                        "flex h-9 items-center justify-center rounded-xl text-xs font-extrabold tabular-nums transition-colors",
                        picked
                          ? "bg-[var(--brand)] text-white"
                          : "bg-[var(--bg-subtle)] text-[var(--text-secondary)]",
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
                  disabled={manualSelected.length !== 6 || manualGames.length >= 5}
                  onClick={addManualGame}
                  className="inline-flex h-10 flex-1 items-center justify-center gap-1 rounded-xl bg-[var(--bg-subtle)] text-xs font-bold disabled:opacity-50"
                >
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>게임 추가 ({manualGames.length}/5)</span>
                </button>
                <button
                  type="button"
                  disabled={
                    (manualGames.length === 0 && manualSelected.length !== 6) ||
                    manualCheckMutation.isPending
                  }
                  onClick={() => manualCheckMutation.mutate()}
                  className="inline-flex h-10 flex-1 items-center justify-center rounded-xl bg-[var(--brand)] text-xs font-extrabold text-white disabled:opacity-50"
                >
                  당첨 확인
                </button>
              </div>

              {manualGames.length > 0 && (
                <div className="space-y-1.5 rounded-2xl bg-[var(--bg-subtle)] p-3">
                  {manualGames.map((g, idx) => (
                    <div key={g.id} className="flex items-center justify-between">
                      <div className="flex items-center gap-1.5">
                        <span className="w-4 text-xs font-black text-[var(--text-muted)]">
                          {["A", "B", "C", "D", "E"][idx]}
                        </span>
                        {g.numbers.map((n) => (
                          <LottoBall key={n} number={n} size="sm" />
                        ))}
                      </div>
                      <button
                        type="button"
                        onClick={() => setManualGames((prev) => prev.filter((x) => x.id !== g.id))}
                        aria-label="게임 삭제"
                        className="text-[var(--text-muted)]"
                      >
                        <X className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </div>
                  ))}
                  <button
                    type="button"
                    onClick={quickSaveManualPick}
                    className="mt-1 w-full rounded-xl bg-[var(--bg-surface)] py-2 text-xs font-bold text-[var(--brand)]"
                  >
                    확인 없이 바로 가계부에 저장
                  </button>
                </div>
              )}
            </div>
          )}

          {qrError && (
            <p className="rounded-xl bg-[var(--danger-soft)] px-3 py-2 text-xs font-bold text-[var(--danger)]">
              {qrError}
            </p>
          )}

          {saveFeedback && (
            <p className="rounded-xl bg-[var(--success-soft)] px-3 py-2 text-xs font-bold text-[var(--success)]">
              {saveFeedback}
            </p>
          )}

          {checkResult && (
            <div className="space-y-3 rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-subtle)] p-4">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-xs font-bold text-[var(--text-muted)]">
                    제 {checkResult.round}회 확인 결과
                  </p>
                  <p className="text-lg font-extrabold">
                    {checkResult.status === "won"
                      ? `${checkResult.best_rank}등 당첨 · ${formatKrw(checkResult.total_net_prize_krw)}`
                      : checkResult.status === "pending"
                        ? "추첨 대기 중"
                        : "아쉽게도 낙첨입니다"}
                  </p>
                </div>
                {checkResult.claim_deadline && checkResult.status === "won" && (
                  <span className="rounded-lg bg-[var(--bg-surface)] px-2.5 py-1 text-[11px] font-bold text-[var(--text-secondary)]">
                    수령 기한 {formatDateKr(checkResult.claim_deadline)}
                  </span>
                )}
              </div>

              <div className="space-y-2">
                {checkResult.games.map((g) => {
                  const matchedSet = new Set(g.matched_numbers);
                  return (
                    <div key={g.game_label} className="flex items-center gap-2">
                      <span className="w-4 text-xs font-black text-[var(--text-muted)]">
                        {g.game_label}
                      </span>
                      <div className="flex flex-wrap gap-1.5">
                        {g.numbers.map((num) => (
                          <LottoBall
                            key={num}
                            number={num}
                            size="sm"
                            matched={checkResult.status !== "pending" && matchedSet.has(num)}
                            dimmed={checkResult.status !== "pending" && !matchedSet.has(num)}
                          />
                        ))}
                      </div>
                      <span className="ml-auto text-[11px] font-bold text-[var(--text-secondary)]">
                        {g.result_label}
                      </span>
                    </div>
                  );
                })}
              </div>

              <button
                type="button"
                disabled={saveResultMutation.isPending}
                onClick={() => saveResultMutation.mutate()}
                className="inline-flex min-h-[46px] w-full items-center justify-center gap-2 rounded-2xl bg-[var(--brand)] text-sm font-extrabold text-white disabled:opacity-50"
              >
                <Bookmark className="h-4 w-4" aria-hidden="true" />
                <span>{saveResultMutation.isPending ? "저장 중..." : "가계부에 바로 저장"}</span>
              </button>
            </div>
          )}
        </section>
      )}

      <OmrSheet
        open={omrState.open}
        round={omrState.round}
        games={omrState.games}
        onClose={() => setOmrState((prev) => ({ ...prev, open: false }))}
      />
    </div>
  );
}
