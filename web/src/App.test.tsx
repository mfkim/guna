import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ThemeProvider } from "@/lib/theme";
import { App } from "./App";

describe("구나 v2 foundation shell", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.classList.remove("dark");
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders pure Korean brand name, live Postgres 18 status, and toggles theme", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        return new Response(
          JSON.stringify({
            status: "ok",
            database: "connected",
            postgres_version: "18.1",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }),
    );

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <ThemeProvider>
        <QueryClientProvider client={qc}>
          <App />
        </QueryClientProvider>
      </ThemeProvider>,
    );

    expect(screen.getByText("구나")).toBeInTheDocument();
    expect(document.body.textContent).not.toContain("(guna)");
    expect(await screen.findByText("PostgreSQL 18.1")).toBeInTheDocument();
    expect(screen.getByText("연결됨")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "다크 모드로 전환" }));
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "라이트 모드로 전환" }));
    expect(document.documentElement.classList.contains("dark")).toBe(false);
  });
});
