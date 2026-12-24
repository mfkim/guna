import type { components } from "@/api/schema";
import { computeDaysUntil } from "@/lib/schedule";
import { useCallback, useEffect, useState } from "react";

export type TicketCheckResponse = components["schemas"]["TicketCheckResponse"];
export type LedgerSyncEntry = components["schemas"]["LedgerSyncEntry"];

export interface LocalLedgerGame {
  game_label: string;
  purchase_type: string;
  numbers: number[];
}

export interface LocalLedgerTicket {
  client_entry_id: string;
  source: "qr" | "manual";
  qr_payload?: string;
  round: number;
  ticket_fingerprint: string | null;
  has_tr_code: boolean;
  games: LocalLedgerGame[];
  game_count: number;
  total_cost_krw: number;
  status: "pending" | "won" | "lost";
  best_rank: number | null;
  win_count: number;
  rank_counts: Record<string, number>;
  total_gross_prize_krw: number;
  total_tax_krw: number;
  total_net_prize_krw: number;
  claim_deadline: string | null;
  is_claimed: boolean;
  memo: string | null;
  purchased_at: string;
}

export interface LocalLedgerSummary {
  total_tickets: number;
  pending_tickets: number;
  won_tickets: number;
  lost_tickets: number;
  total_spent_krw: number;
  total_gross_prize_krw: number;
  total_tax_krw: number;
  total_net_prize_krw: number;
  net_profit_krw: number;
  roi_pct: number;
  unclaimed_won_count: number;
  unclaimed_net_prize_krw: number;
  nearest_claim_deadline: string | null;
  nearest_claim_d_day: number | null;
  qr_verified_wins: number;
  best_qr_rank: number | null;
}

export const LOCAL_LEDGER_KEY = "guna_local_ledger_v1";

function createEntryId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `local-${crypto.randomUUID()}`;
  }
  return `local-${Date.now()}-${Math.floor(Math.random() * 100_000)}`;
}

function buildRankCounts(result: TicketCheckResponse): Record<string, number> {
  const counts: Record<string, number> = { "1": 0, "2": 0, "3": 0, "4": 0, "5": 0 };
  for (const game of result.games) {
    if (game.rank !== null && game.rank !== undefined && game.rank >= 1 && game.rank <= 5) {
      counts[String(game.rank)] = (counts[String(game.rank)] ?? 0) + 1;
    }
  }
  return counts;
}

export function loadLocalTickets(): LocalLedgerTicket[] {
  try {
    const raw = window.localStorage.getItem(LOCAL_LEDGER_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(
      (item): item is LocalLedgerTicket =>
        typeof item === "object" &&
        item !== null &&
        typeof item.client_entry_id === "string" &&
        typeof item.round === "number" &&
        Array.isArray(item.games),
    );
  } catch {
    return [];
  }
}

export function saveLocalTickets(tickets: LocalLedgerTicket[]): void {
  try {
    window.localStorage.setItem(LOCAL_LEDGER_KEY, JSON.stringify(tickets));
  } catch {
    // ignore quota errors
  }
}

export function createLocalQrTicket(
  qrPayload: string,
  result: TicketCheckResponse,
  memo?: string,
): LocalLedgerTicket {
  return {
    client_entry_id: createEntryId(),
    source: "qr",
    qr_payload: qrPayload.trim(),
    round: result.round,
    ticket_fingerprint: result.ticket_fingerprint ?? null,
    has_tr_code: result.has_tr_code,
    games: result.games.map((g) => ({
      game_label: g.game_label,
      purchase_type: g.purchase_type,
      numbers: [...g.numbers],
    })),
    game_count: result.games.length,
    total_cost_krw: result.total_cost_krw,
    status: (result.status as "pending" | "won" | "lost") ?? "pending",
    best_rank: result.best_rank ?? null,
    win_count: result.win_count,
    rank_counts: buildRankCounts(result),
    total_gross_prize_krw: result.total_gross_prize_krw,
    total_tax_krw: result.total_tax_krw,
    total_net_prize_krw: result.total_net_prize_krw,
    claim_deadline: result.claim_deadline ?? null,
    is_claimed: false,
    memo: memo?.trim() || null,
    purchased_at: new Date().toISOString(),
  };
}

export function createLocalManualTicket(
  result: TicketCheckResponse,
  memo?: string,
): LocalLedgerTicket {
  return {
    client_entry_id: createEntryId(),
    source: "manual",
    round: result.round,
    ticket_fingerprint: null,
    has_tr_code: false,
    games: result.games.map((g) => ({
      game_label: g.game_label,
      purchase_type: g.purchase_type,
      numbers: [...g.numbers],
    })),
    game_count: result.games.length,
    total_cost_krw: result.total_cost_krw,
    status: (result.status as "pending" | "won" | "lost") ?? "pending",
    best_rank: result.best_rank ?? null,
    win_count: result.win_count,
    rank_counts: buildRankCounts(result),
    total_gross_prize_krw: result.total_gross_prize_krw,
    total_tax_krw: result.total_tax_krw,
    total_net_prize_krw: result.total_net_prize_krw,
    claim_deadline: result.claim_deadline ?? null,
    is_claimed: false,
    memo: memo?.trim() || null,
    purchased_at: new Date().toISOString(),
  };
}

export function summarizeLocalTickets(
  tickets: LocalLedgerTicket[],
  now: Date = new Date(),
): LocalLedgerSummary {
  let pending = 0;
  let won = 0;
  let lost = 0;
  let spent = 0;
  let gross = 0;
  let tax = 0;
  let net = 0;
  let unclaimedCount = 0;
  let unclaimedNet = 0;
  let nearestDeadline: string | null = null;
  let qrWins = 0;
  let bestQrRank: number | null = null;

  for (const t of tickets) {
    if (t.status === "pending") pending += 1;
    else if (t.status === "won") won += 1;
    else lost += 1;

    spent += t.total_cost_krw;
    gross += t.total_gross_prize_krw;
    tax += t.total_tax_krw;
    net += t.total_net_prize_krw;

    if (t.status === "won" && !t.is_claimed) {
      unclaimedCount += 1;
      unclaimedNet += t.total_net_prize_krw;
      if (t.claim_deadline && (!nearestDeadline || t.claim_deadline < nearestDeadline)) {
        nearestDeadline = t.claim_deadline;
      }
    }

    if (t.source === "qr" && t.status === "won") {
      qrWins += t.win_count;
      if (t.best_rank !== null && (bestQrRank === null || t.best_rank < bestQrRank)) {
        bestQrRank = t.best_rank;
      }
    }
  }

  const netProfit = net - spent;
  const roiPct = spent > 0 ? Math.round((netProfit / spent) * 10_000) / 100 : 0;

  return {
    total_tickets: tickets.length,
    pending_tickets: pending,
    won_tickets: won,
    lost_tickets: lost,
    total_spent_krw: spent,
    total_gross_prize_krw: gross,
    total_tax_krw: tax,
    total_net_prize_krw: net,
    net_profit_krw: netProfit,
    roi_pct: roiPct,
    unclaimed_won_count: unclaimedCount,
    unclaimed_net_prize_krw: unclaimedNet,
    nearest_claim_deadline: nearestDeadline,
    nearest_claim_d_day: computeDaysUntil(nearestDeadline, now),
    qr_verified_wins: qrWins,
    best_qr_rank: bestQrRank,
  };
}

export function toSyncPayload(tickets: LocalLedgerTicket[]): LedgerSyncEntry[] {
  return tickets.map((t) => {
    if (t.source === "qr") {
      return {
        client_entry_id: t.client_entry_id,
        source: "qr",
        qr_payload: t.qr_payload ?? null,
        memo: t.memo,
        is_claimed: t.is_claimed,
        purchased_at: t.purchased_at,
      };
    }
    return {
      client_entry_id: t.client_entry_id,
      source: "manual",
      round: t.round,
      games: t.games.map((g) => [...g.numbers]),
      memo: t.memo,
      is_claimed: t.is_claimed,
      purchased_at: t.purchased_at,
    };
  });
}

export function useLocalLedger() {
  const [tickets, setTickets] = useState<LocalLedgerTicket[]>(() =>
    typeof window === "undefined" ? [] : loadLocalTickets(),
  );

  useEffect(() => {
    saveLocalTickets(tickets);
  }, [tickets]);

  const addQrTicket = useCallback(
    (qrPayload: string, result: TicketCheckResponse, memo?: string) => {
      let duplicate = false;
      setTickets((prev) => {
        if (
          result.ticket_fingerprint &&
          prev.some((t) => t.ticket_fingerprint === result.ticket_fingerprint)
        ) {
          duplicate = true;
          return prev;
        }
        return [createLocalQrTicket(qrPayload, result, memo), ...prev];
      });
      return { duplicate };
    },
    [],
  );

  const addManualTicket = useCallback((result: TicketCheckResponse, memo?: string) => {
    const entry = createLocalManualTicket(result, memo);
    setTickets((prev) => [entry, ...prev]);
    return entry;
  }, []);

  const toggleClaimed = useCallback((clientEntryId: string) => {
    setTickets((prev) =>
      prev.map((t) =>
        t.client_entry_id === clientEntryId ? { ...t, is_claimed: !t.is_claimed } : t,
      ),
    );
  }, []);

  const removeTicket = useCallback((clientEntryId: string) => {
    setTickets((prev) => prev.filter((t) => t.client_entry_id !== clientEntryId));
  }, []);

  const clearTickets = useCallback((clientEntryIds?: string[]) => {
    if (!clientEntryIds) {
      setTickets([]);
      return;
    }
    const idSet = new Set(clientEntryIds);
    setTickets((prev) => prev.filter((t) => !idSet.has(t.client_entry_id)));
  }, []);

  const summary = summarizeLocalTickets(tickets);

  return {
    tickets,
    summary,
    addQrTicket,
    addManualTicket,
    toggleClaimed,
    removeTicket,
    clearTickets,
  };
}
