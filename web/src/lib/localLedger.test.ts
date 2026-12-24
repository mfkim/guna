import { describe, expect, it } from "vitest";
import {
  type TicketCheckResponse,
  createLocalManualTicket,
  createLocalQrTicket,
  summarizeLocalTickets,
  toSyncPayload,
} from "./localLedger";
import { computeDaysUntil, estimateAfterTaxPrize, formatCountdownParts } from "./schedule";

function mockCheckResult(overrides: Partial<TicketCheckResponse> = {}): TicketCheckResponse {
  return {
    round: 1254,
    status: "won",
    drawn_on: "2026-12-19",
    scheduled_draw_date: "2026-12-19",
    claim_deadline: "2027-12-20",
    winning_numbers: [1, 2, 3, 4, 5, 6],
    bonus_number: 7,
    ticket_fingerprint: "abc123",
    has_tr_code: true,
    total_cost_krw: 2000,
    total_gross_prize_krw: 55_000,
    total_tax_krw: 0,
    total_net_prize_krw: 55_000,
    best_rank: 4,
    win_count: 2,
    games: [
      {
        game_label: "A",
        purchase_type: "auto",
        numbers: [1, 2, 3, 4, 20, 21],
        matched_numbers: [1, 2, 3, 4],
        bonus_matched: false,
        rank: 4,
        result_label: "4등 당첨",
        gross_prize_krw: 50_000,
        tax_krw: 0,
        net_prize_krw: 50_000,
        prize_is_estimated: false,
      },
      {
        game_label: "B",
        purchase_type: "manual",
        numbers: [1, 2, 3, 20, 21, 22],
        matched_numbers: [1, 2, 3],
        bonus_matched: false,
        rank: 5,
        result_label: "5등 당첨",
        gross_prize_krw: 5_000,
        tax_krw: 0,
        net_prize_krw: 5_000,
        prize_is_estimated: false,
      },
    ],
    ...overrides,
  };
}

describe("schedule helpers", () => {
  it("computes KST countdown to next Saturday 20:35 draw", () => {
    // Thursday 2026-12-24 21:00 KST (12:00 UTC)
    const parts = formatCountdownParts(new Date("2026-12-24T12:00:00Z"));
    expect(parts.days).toBe(1);
    expect(parts.hours).toBe(23);
    expect(parts.minutes).toBe(35);
    expect(parts.isDrawDay).toBe(false);
    expect(parts.targetKstLabel).toBe("12월 26일(토) 20:35");
  });

  it("estimates Korean lottery after-tax prize accurately", () => {
    expect(estimateAfterTaxPrize(50_000)).toBe(50_000);
    expect(estimateAfterTaxPrize(2_000_000)).toBe(2_000_000);
    // 100M KRW: taxable = 99,999,000 -> 22% tax = 21,999,780
    expect(estimateAfterTaxPrize(100_000_000)).toBe(78_000_220);
  });

  it("computes KST D-day accurately", () => {
    expect(computeDaysUntil("2027-01-01", new Date("2026-12-24T12:00:00Z"))).toBe(8);
    expect(computeDaysUntil(null)).toBeNull();
  });
});

describe("localLedger helpers", () => {
  it("summarizes ROI, unclaimed D-day, and builds sync payloads", () => {
    const qrTicket = createLocalQrTicket(
      "https://m.dhlottery.co.kr/?v=1254q010203042021m010203202122",
      mockCheckResult(),
      "첫 당첨",
    );
    const manualTicket = createLocalManualTicket(
      mockCheckResult({
        ticket_fingerprint: null,
        has_tr_code: false,
        status: "lost",
        best_rank: null,
        win_count: 0,
        total_cost_krw: 3000,
        total_gross_prize_krw: 0,
        total_tax_krw: 0,
        total_net_prize_krw: 0,
        claim_deadline: null,
      }),
    );

    const summary = summarizeLocalTickets(
      [qrTicket, manualTicket],
      new Date("2026-12-24T12:00:00Z"),
    );
    expect(summary.total_tickets).toBe(2);
    expect(summary.won_tickets).toBe(1);
    expect(summary.lost_tickets).toBe(1);
    expect(summary.total_spent_krw).toBe(5000);
    expect(summary.total_net_prize_krw).toBe(55_000);
    expect(summary.net_profit_krw).toBe(50_000);
    expect(summary.roi_pct).toBe(1000);
    expect(summary.qr_verified_wins).toBe(2);
    expect(summary.best_qr_rank).toBe(4);
    expect(summary.unclaimed_won_count).toBe(1);
    expect(summary.nearest_claim_d_day).toBe(361);

    const sync = toSyncPayload([qrTicket, manualTicket]);
    expect(sync).toHaveLength(2);
    expect(sync[0]?.source).toBe("qr");
    expect(sync[1]?.source).toBe("manual");
  });
});
