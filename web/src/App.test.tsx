import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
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

describe("App navigation shell", () => {
  it("switches dashboard tabs cleanly", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () =>
          new Response(
            JSON.stringify({ status: "ok", database: "connected", latest_round: 1254 }),
            {
              status: 200,
              headers: { "Content-Type": "application/json" },
            },
          ),
      ),
    );
    const { App } = await import("./App");
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <App />
      </QueryClientProvider>,
    );

    expect(screen.getByText("LOTTO 6/45 QUANT LAB")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "워크포워드 백테스트" }));
    expect(await screen.findByText("워크포워드 백테스트 설정")).toBeInTheDocument();
    vi.unstubAllGlobals();
  });
});
