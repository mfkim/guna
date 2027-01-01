import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "@/lib/auth";
import { ThemeProvider } from "@/lib/theme";
import { App } from "./App";

describe("구나 v2 4-tab shell", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.classList.remove("dark");
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders pure Korean branding, live Postgres 18 status, 4 tabs, and theme toggle", async () => {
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
        return new Response(
          JSON.stringify({
            status: "ok",
            database: "connected",
            postgres_version: "18.7",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }),
    );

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
    expect(await screen.findByText("PostgreSQL 18.7")).toBeInTheDocument();
    expect(screen.getByText("연결됨")).toBeInTheDocument();

    // Theme toggle
    fireEvent.click(screen.getByRole("button", { name: "다크 모드로 전환" }));
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "라이트 모드로 전환" }));
    expect(document.documentElement.classList.contains("dark")).toBe(false);

    // 4-tab navigation
    const desktopNav = screen.getByRole("navigation", { name: "주요 메뉴" });
    expect(desktopNav.querySelectorAll("button")).toHaveLength(4);
    fireEvent.click(screen.getByRole("button", { name: "QR·가계부 열기" }));
    expect(screen.getByRole("heading", { name: "QR · 가계부" })).toBeInTheDocument();
  });
});
