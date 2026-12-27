import { AuthProvider } from "@/lib/auth";
import { ThemeProvider } from "@/lib/theme";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiProblemError, unwrap } from "./api/client";
import { LottoBall } from "./components/LottoBall";
import { formatCompactKrw, formatPValue } from "./lib/format";

describe("LottoBall", () => {
  it("renders accessible label for regular and bonus balls across color zones", () => {
    render(
      <div>
        <LottoBall number={7} />
        <LottoBall number={45} isBonus />
      </div>,
    );
    expect(screen.getByLabelText("번호 7")).toHaveTextContent("7");
    expect(screen.getByLabelText("보너스 번호 45")).toHaveTextContent("45");
  });
});

describe("format utilities & RFC 9457 error unwrapping", () => {
  it("formats KRW amounts and p-values accurately", () => {
    expect(formatCompactKrw(2_140_000_000)).toBe("21.4억원");
    expect(formatCompactKrw(50_000)).toBe("5만원");
    expect(formatPValue(0.00001)).toBe("< 0.0001");
    expect(formatPValue(0.45678)).toBe("0.4568");
  });

  it("throws ApiProblemError on non-OK RFC 9457 responses", () => {
    const res = new Response(null, { status: 409 });
    expect(() =>
      unwrap({
        error: {
          status: 409,
          title: "Duplicate prediction",
          detail: "round 1255 already registered",
        },
        response: res,
      }),
    ).toThrow(ApiProblemError);
  });
});

describe("guna mobile-first App shell", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.classList.remove("dark");
    window.scrollTo = vi.fn();
  });

  it("switches 5 tabs, toggles light/dark theme, and scans & saves QR to local ledger", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url =
          typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
        if (url.includes("/api/v1/auth/refresh")) {
          return new Response(JSON.stringify({ status: 401, title: "Unauthorized" }), {
            status: 401,
            headers: { "Content-Type": "application/problem+json" },
          });
        }
        if (url.includes("/health/ready")) {
          return new Response(
            JSON.stringify({ status: "ok", database: "connected", latest_round: 1254 }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        if (url.includes("/api/v1/draws/latest")) {
          return new Response(
            JSON.stringify({
              round: 1254,
              drawn_on: "2026-12-19",
              numbers: [1, 2, 3, 4, 5, 6],
              bonus: 7,
              first_winners: 10,
              first_prize_amount: 2_000_000_000,
              first_auto_winners: 7,
              first_manual_winners: 3,
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        if (url.includes("/api/v1/community/posts")) {
          return new Response(
            JSON.stringify({
              total: 1,
              limit: 4,
              offset: 0,
              items: [
                {
                  id: 101,
                  category: "win_cert",
                  title: "이번 주 4등 당첨 인증합니다!",
                  content: "구나로 QR 찍자마자 확인했어요",
                  round: 1254,
                  shared_numbers: null,
                  ticket_ledger_id: 1,
                  verified_rank: 4,
                  verified_net_prize_krw: 50_000,
                  like_count: 14,
                  comment_count: 6,
                  liked_by_me: false,
                  author: {
                    user_id: 7,
                    nickname: "행운왕",
                    avatar_url: null,
                    best_rank: 4,
                    best_rank_wins: 2,
                    frame_code: "rank_4",
                    representative_badge: "rank_4",
                    compact_rank_tag: "4등·2",
                    compact_total_tag: "총 2회",
                    current_title_label: "첫 손맛",
                  },
                  created_at: "2026-12-27T10:00:00Z",
                  updated_at: "2026-12-27T10:00:00Z",
                },
              ],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        if (url.includes("/api/v1/battle/current")) {
          return new Response(
            JSON.stringify({
              latest_drawn_round: 1254,
              target_round: 1255,
              latest_scored_round: null,
              participant_count: 12,
              my_entry: null,
              entries: [],
              last_round_top: [],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        if (url.includes("/api/v1/battle/leaderboard")) {
          return new Response(JSON.stringify({ round_filter: null, total: 0, items: [] }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
        if (url.includes("/api/v1/tickets/scan-qr")) {
          return new Response(
            JSON.stringify({
              round: 1254,
              status: "won",
              drawn_on: "2026-12-19",
              scheduled_draw_date: "2026-12-19",
              claim_deadline: "2027-12-20",
              winning_numbers: [1, 2, 3, 4, 5, 6],
              bonus_number: 7,
              ticket_fingerprint: "fp-demo-1",
              has_tr_code: true,
              total_cost_krw: 1000,
              total_gross_prize_krw: 50_000,
              total_tax_krw: 0,
              total_net_prize_krw: 50_000,
              best_rank: 4,
              win_count: 1,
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
              ],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        return new Response(JSON.stringify({ total: 0, items: [] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }),
    );

    const { App } = await import("./App");
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <ThemeProvider>
        <QueryClientProvider client={qc}>
          <AuthProvider>
            <App />
          </AuthProvider>
        </QueryClientProvider>
      </ThemeProvider>,
    );

    expect(screen.getByText("구나")).toBeInTheDocument();
    expect(await screen.findByText("제 1254회")).toBeInTheDocument();
    expect(await screen.findByText("이번 주 4등 당첨 인증합니다!")).toBeInTheDocument();
    expect(await screen.findByText("제 1255회 · 12명 도전 중")).toBeInTheDocument();

    // Theme toggle switches light <-> dark
    fireEvent.click(screen.getByRole("button", { name: "다크 모드로 전환" }));
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "라이트 모드로 전환" }));
    expect(document.documentElement.classList.contains("dark")).toBe(false);

    // Jump to QR scanner and check a sample ticket
    fireEvent.click(screen.getByRole("button", { name: "QR 바로 찍고 당첨 확인" }));
    expect(await screen.findByText("동행복권 QR 바로 확인")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "최신 회차 샘플" }));
    expect(await screen.findByText("또 4등 됐구나!")).toBeInTheDocument();

    // Save to guest local ledger
    fireEvent.click(screen.getByRole("button", { name: "내 가계부에 저장하기" }));
    expect(await screen.findByText("이 기기 가계부에 저장했어요")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "가계부 (1)" })).toBeInTheDocument();

    vi.unstubAllGlobals();
  });
});
