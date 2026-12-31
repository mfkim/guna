import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LegalFooter } from "./LegalFooter";

describe("LegalFooter", () => {
  it("renders responsible play notice and opens/switches/closes policy modal", () => {
    render(<LegalFooter />);

    expect(screen.getByText(/동행복권 공식 서비스가 아니며/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "1336" })).toHaveAttribute("href", "tel:1336");

    fireEvent.click(screen.getByRole("button", { name: "개인정보처리방침" }));
    const dialog = screen.getByRole("dialog", { name: "구나 정책 및 고지 안내" });
    expect(dialog).toBeInTheDocument();
    expect(within(dialog).getByText(/Argon2id/)).toBeInTheDocument();

    fireEvent.click(within(dialog).getByRole("button", { name: "이용약관" }));
    expect(within(dialog).getByText(/1\. 서비스 성격/)).toBeInTheDocument();

    fireEvent.click(within(dialog).getByRole("button", { name: "건전성·면책 고지" }));
    expect(within(dialog).getByText(/3\. 건전한 복권 문화 · 상담 안내/)).toBeInTheDocument();

    fireEvent.click(within(dialog).getByRole("button", { name: "닫기" }));
    expect(
      screen.queryByRole("dialog", { name: "구나 정책 및 고지 안내" }),
    ).not.toBeInTheDocument();
  });
});
