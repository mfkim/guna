import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "@/lib/auth";
import { ThemeProvider } from "@/lib/theme";
import { App } from "./App";

function mockFetch(input: RequestInfo | URL) {
  const url =
    typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
  if (url.includes("/api/v1/auth/refresh")) {
    return Promise.resolve(
      new Response(JSON.stringify({ status: 401, title: "Unauthorized" }), {
        status: 401,
        headers: { "Content-Type": "application/problem+json" },
      }),
    );
  }
  if (url.includes("/api/v1/draws/latest")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          latest: {
            round: 1256,
            drawn_on: "2026-12-26",
            numbers: [3, 9, 15, 22, 34, 41],
            bonus: 7,
            first_prize_amount: 2_500_000_000,
            first_prize_net_amount: 1_708_000_000,
            first_winners: 10,
            second_prize_amount: 55_000_000,
            third_prize_amount: 1_500_000,
            total_sales: 110_000_000_000,
          },
          total_rounds: 1256,
          next_round: 1257,
          next_draw_at: "2027-01-02T20:35:00+09:00",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
  }
  if (url.includes("/api/v1/picks/generate")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          style: "balanced",
          next_round: 1257,
          games: [
            {
              game_label: "A",
              numbers: [4, 12, 19, 27, 35, 44],
              high_count: 2,
              sum_value: 141,
              odd_count: 3,
              summary: "구간·홀짝 균형 조합",
            },
          ],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
  }
  return Promise.resolve(
    new Response(
      JSON.stringify({
        status: "ok",
        database: "connected",
        postgres_version: "18.7",
      }),
      { status: 200, headers: { "Content-Type": "application/json" } },
    ),
  );
}

describe("구나 v2 4-tab shell & Step 4 flows", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.classList.remove("dark");
    vi.stubGlobal("fetch", vi.fn(mockFetch));
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders pure Korean branding, latest draw, 4 tabs, and theme toggle", async () => {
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
    expect(document.body.textContent).not.toContain("(guna)");
    expect(await screen.findByText(/PostgreSQL 18\.7/)).toBeInTheDocument();
    expect(await screen.findByText("제 1256회")).toBeInTheDocument();
    expect(screen.getByText("연결됨")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "다크 모드로 전환" }));
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "라이트 모드로 전환" }));
    expect(document.documentElement.classList.contains("dark")).toBe(false);

    const desktopNav = screen.getByRole("navigation", { name: "주요 메뉴" });
    expect(desktopNav.querySelectorAll("button")).toHaveLength(4);
  });

  it("supports 1-tap recommendation save straight into ledger", async () => {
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

    fireEvent.click(screen.getByRole("button", { name: "번호 뽑고 저장" }));
    expect(await screen.findByText("뽑고, 바로 가계부에 담기")).toBeInTheDocument();
    expect(await screen.findByText("고번호 2 · 합계 141")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "선택한 1게임 가계부에 바로 저장" }));
    expect(await screen.findByText(/가계부에 저장되었어요/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "가계부에서 보기" }));
    expect(await screen.findByText("제 1257회")).toBeInTheDocument();
    expect(screen.getByText("추천 저장")).toBeInTheDocument();
  });
});
