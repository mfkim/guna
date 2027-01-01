import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider, useAuth } from "@/lib/auth";
import { ThemeProvider } from "@/lib/theme";
import { AuthSheet } from "./AuthSheet";

function Trigger() {
  const { user, openAuthSheet } = useAuth();
  return (
    <div>
      <button type="button" onClick={() => openAuthSheet("테스트 안내")}>
        열기
      </button>
      {user && <span data-testid="signed-in">{user.nickname}</span>}
    </div>
  );
}

describe("AuthSheet", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("hides unconfigured social buttons, toggles password visibility, checks nickname, and registers", async () => {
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
        if (url.includes("/api/v1/auth/providers")) {
          return new Response(JSON.stringify({ kakao: false, google: false }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
        if (url.includes("/api/v1/auth/check-nickname")) {
          return new Response(
            JSON.stringify({ nickname: "행운고래", available: true, reason: null }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        if (url.includes("/api/v1/auth/register")) {
          return new Response(
            JSON.stringify({
              access_token: "tok-123",
              token_type: "bearer",
              expires_in: 900,
              user: {
                id: 1,
                email: "me@example.com",
                nickname: "행운고래",
                created_at: "2027-01-01T08:00:00Z",
              },
            }),
            { status: 201, headers: { "Content-Type": "application/json" } },
          );
        }
        return new Response("{}", { status: 404 });
      }),
    );

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <ThemeProvider>
        <QueryClientProvider client={qc}>
          <AuthProvider>
            <Trigger />
            <AuthSheet />
          </AuthProvider>
        </QueryClientProvider>
      </ThemeProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: "열기" }));
    expect(
      await screen.findByRole("dialog", { name: "구나 로그인 및 회원가입" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("카카오로 계속하기")).not.toBeInTheDocument();
    expect(screen.queryByText("구글로 계속하기")).not.toBeInTheDocument();

    // Switch to signup mode
    fireEvent.click(screen.getByRole("button", { name: "회원가입" }));

    // Password eye toggle
    const pwInput = screen.getByLabelText("비밀번호 (8자 이상)");
    expect(pwInput).toHaveAttribute("type", "password");
    fireEvent.click(screen.getByRole("button", { name: "비밀번호 보기" }));
    expect(pwInput).toHaveAttribute("type", "text");

    // Fill fields & wait for debounced nickname check
    fireEvent.change(screen.getByLabelText("이메일"), { target: { value: "me@example.com" } });
    fireEvent.change(screen.getByLabelText("닉네임 (2~12자)"), { target: { value: "행운고래" } });
    fireEvent.change(pwInput, { target: { value: "StrongPassword123" } });

    expect(await screen.findByText("사용할 수 있는 닉네임입니다.")).toBeInTheDocument();

    // Submit registration
    fireEvent.click(screen.getByRole("button", { name: "가입하기" }));
    await waitFor(() => {
      expect(screen.getByTestId("signed-in")).toHaveTextContent("행운고래");
    });
  });
});
