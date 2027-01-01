import type { components } from "@/api/schema";

export type LedgerSource = components["schemas"]["LedgerEntryResponse"]["source"];
export type PurchaseType = components["schemas"]["ScoredGameResponse"]["purchase_type"];
export type TicketStatus = components["schemas"]["TicketCheckResponse"]["status"];
export type ScoredGame = components["schemas"]["ScoredGameResponse"];
export type LedgerEntry = components["schemas"]["LedgerEntryResponse"];
export type LedgerSummary = components["schemas"]["LedgerSummaryResponse"];
export type DrawInfo = components["schemas"]["DrawResponse"];
export type LedgerCreatePayload = components["schemas"]["LedgerCreateRequest"];

export interface LocalLedgerEntry {
  client_entry_id: string;
  round: number;
  source: LedgerSource;
  qr_payload: string | null;
  ticket_fingerprint: string | null;
  is_qr_verified: boolean;
  is_purchased: boolean;
  status: TicketStatus;
  drawn_on: string | null;
  scheduled_draw_date: string;
  claim_deadline: string | null;
  is_claimed: boolean;
  memo: string | null;
  game_count: number;
  total_cost_krw: number;
  total_gross_prize_krw: number;
  total_tax_krw: number;
  total_net_prize_krw: number;
  best_rank: number | null;
  win_count: number;
  winning_numbers: number[] | null;
  bonus_number: number | null;
  games: ScoredGame[];
  created_at: string;
}

const STORAGE_KEY = "guna_local_ledger_v2";
const CHANGE_EVENT = "guna:local-ledger-changed";
const GAME_LABELS = ["A", "B", "C", "D", "E"];

function emitChange(): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(CHANGE_EVENT));
  }
}

export function subscribeLocalLedger(listener: () => void): () => void {
  if (typeof window === "undefined") return () => {};
  window.addEventListener(CHANGE_EVENT, listener);
  window.addEventListener("storage", listener);
  return () => {
    window.removeEventListener(CHANGE_EVENT, listener);
    window.removeEventListener("storage", listener);
  };
}

export function makeClientEntryId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `local-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export function unitPriceForRound(round: number): number {
  return round <= 87 ? 2000 : 1000;
}

export function scheduledDrawDateForRound(round: number): string {
  const base = Date.UTC(2002, 11, 7);
  const dt = new Date(base + (round - 1) * 7 * 86_400_000);
  const y = dt.getUTCFullYear();
  const m = String(dt.getUTCMonth() + 1).padStart(2, "0");
  const d = String(dt.getUTCDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function loadLocalLedger(): LocalLedgerEntry[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as LocalLedgerEntry[]) : [];
  } catch {
    return [];
  }
}

function saveLocalLedger(items: LocalLedgerEntry[]): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
  emitChange();
}

export function addLocalLedgerEntry(entry: LocalLedgerEntry): {
  ok: boolean;
  reason?: string;
} {
  const current = loadLocalLedger();
  if (
    entry.ticket_fingerprint &&
    current.some((item) => item.ticket_fingerprint === entry.ticket_fingerprint)
  ) {
    return { ok: false, reason: "이미 가계부에 저장된 복권입니다." };
  }
  saveLocalLedger([entry, ...current]);
  return { ok: true };
}

export function updateLocalLedgerEntry(
  clientEntryId: string,
  patch: Partial<Pick<LocalLedgerEntry, "is_purchased" | "is_claimed" | "memo">>,
): void {
  const next = loadLocalLedger().map((item) =>
    item.client_entry_id === clientEntryId ? { ...item, ...patch } : item,
  );
  saveLocalLedger(next);
}

export function removeLocalLedgerEntry(clientEntryId: string): void {
  const next = loadLocalLedger().filter((item) => item.client_entry_id !== clientEntryId);
  saveLocalLedger(next);
}

export function clearLocalLedger(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(STORAGE_KEY);
  emitChange();
}

export function buildLocalPickEntry(params: {
  round: number;
  games: Array<{ numbers: number[]; purchase_type: PurchaseType }>;
  isPurchased: boolean;
  memo: string | null;
  source?: LedgerSource;
}): LocalLedgerEntry {
  const unitPrice = unitPriceForRound(params.round);
  const scoredGames: ScoredGame[] = params.games.map((g, idx) => ({
    game_label: GAME_LABELS[idx] ?? String(idx + 1),
    purchase_type: g.purchase_type,
    numbers: [...g.numbers].sort((a, b) => a - b),
    matched_numbers: [],
    bonus_matched: false,
    rank: null,
    result_label: "추첨 대기",
    gross_prize_krw: 0,
    tax_krw: 0,
    net_prize_krw: 0,
    prize_is_estimated: false,
  }));
  return {
    client_entry_id: makeClientEntryId(),
    round: params.round,
    source: params.source ?? "pick",
    qr_payload: null,
    ticket_fingerprint: null,
    is_qr_verified: false,
    is_purchased: params.isPurchased,
    status: "pending",
    drawn_on: null,
    scheduled_draw_date: scheduledDrawDateForRound(params.round),
    claim_deadline: null,
    is_claimed: false,
    memo: params.memo?.trim() ? params.memo.trim() : null,
    game_count: scoredGames.length,
    total_cost_krw: unitPrice * scoredGames.length,
    total_gross_prize_krw: 0,
    total_tax_krw: 0,
    total_net_prize_krw: 0,
    best_rank: null,
    win_count: 0,
    winning_numbers: null,
    bonus_number: null,
    games: scoredGames,
    created_at: new Date().toISOString(),
  };
}

export function summarizeLocalLedger(entries: LocalLedgerEntry[]): LedgerSummary {
  const purchased = entries.filter((e) => e.is_purchased);
  const watchEntries = entries.length - purchased.length;
  const totalGames = purchased.reduce((acc, e) => acc + e.game_count, 0);
  const totalCost = purchased.reduce((acc, e) => acc + e.total_cost_krw, 0);
  const totalGross = purchased.reduce((acc, e) => acc + e.total_gross_prize_krw, 0);
  const totalTax = purchased.reduce((acc, e) => acc + e.total_tax_krw, 0);
  const totalNet = purchased.reduce((acc, e) => acc + e.total_net_prize_krw, 0);
  const netProfit = totalNet - totalCost;
  const roiPercent = totalCost > 0 ? Math.round((netProfit / totalCost) * 1000) / 10 : 0;
  const winEntries = purchased.filter((e) => e.status === "won").length;
  const pendingEntries = purchased.filter((e) => e.status === "pending").length;
  const ranks = purchased.map((e) => e.best_rank).filter((r): r is number => r !== null);
  return {
    purchased_entries: purchased.length,
    watch_entries: watchEntries,
    total_games: totalGames,
    total_cost_krw: totalCost,
    total_gross_prize_krw: totalGross,
    total_tax_krw: totalTax,
    total_net_prize_krw: totalNet,
    net_profit_krw: netProfit,
    roi_percent: roiPercent,
    win_entries: winEntries,
    pending_entries: pendingEntries,
    best_rank: ranks.length > 0 ? Math.min(...ranks) : null,
  };
}

export function toSyncPayloads(entries: LocalLedgerEntry[]): LedgerCreatePayload[] {
  return entries.slice(0, 50).map((item) => {
    if (item.source === "qr" && item.qr_payload) {
      return {
        source: "qr",
        qr_payload: item.qr_payload,
        is_purchased: item.is_purchased,
        memo: item.memo,
        client_entry_id: item.client_entry_id,
      };
    }
    return {
      source: item.source === "qr" ? "manual" : item.source,
      round: item.round,
      games: item.games.map((g) => ({
        numbers: g.numbers,
        purchase_type: g.purchase_type,
      })),
      is_purchased: item.is_purchased,
      memo: item.memo,
      client_entry_id: item.client_entry_id,
    };
  });
}
