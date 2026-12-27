import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { OmrSlipView } from "./OmrSlipView";

describe("OmrSlipView", () => {
  const sampleGames = [
    [1, 7, 15, 22, 31, 42],
    [3, 12, 19, 27, 34, 44],
  ];

  it("renders marked cells for each game in the 7x7 grid", () => {
    const { container } = render(<OmrSlipView games={sampleGames} inline />);
    const markedCells = container.querySelectorAll('[data-marked="true"]');
    expect(markedCells).toHaveLength(12);
    expect(screen.getByLabelText("A게임 15번 마킹")).toBeInTheDocument();
    expect(screen.getByLabelText("B게임 44번 마킹")).toBeInTheDocument();
  });

  it("switches to focus stepper mode and navigates between games", () => {
    const { container } = render(<OmrSlipView games={sampleGames} inline />);
    fireEvent.click(screen.getByRole("button", { name: "1게임 확대" }));

    expect(container.querySelectorAll('[data-marked="true"]')).toHaveLength(6);
    expect(screen.getByText("A (1/2)")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "다음 게임" }));
    expect(screen.getByText("B (2/2)")).toBeInTheDocument();
    expect(screen.getByLabelText("B게임 34번 마킹")).toBeInTheDocument();
  });

  it("copies all formatted numbers to clipboard", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText },
      configurable: true,
    });

    render(<OmrSlipView games={sampleGames} inline />);
    fireEvent.click(screen.getByRole("button", { name: "번호 복사" }));

    await waitFor(() => {
      expect(writeText).toHaveBeenCalledWith("A: 1, 7, 15, 22, 31, 42\nB: 3, 12, 19, 27, 34, 44");
    });
    expect(await screen.findByText("복사됨")).toBeInTheDocument();
  });
});
