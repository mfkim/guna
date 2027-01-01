import { clsx } from "clsx";

function ballColorClass(num: number): string {
  if (num <= 10) return "bg-[#FBC400] text-[#191F28]";
  if (num <= 20) return "bg-[#3182F6] text-white";
  if (num <= 30) return "bg-[#F04452] text-white";
  if (num <= 40) return "bg-[#6B7684] text-white";
  return "bg-[#10B981] text-white";
}

export interface LottoBallProps {
  number: number;
  size?: "sm" | "md" | "lg";
  matched?: boolean;
  dimmed?: boolean;
  bonus?: boolean;
}

export function LottoBall({
  number,
  size = "md",
  matched = false,
  dimmed = false,
  bonus = false,
}: LottoBallProps) {
  const sizeClass =
    size === "sm" ? "h-7 w-7 text-[11px]" : size === "lg" ? "h-10 w-10 text-sm" : "h-8 w-8 text-xs";

  return (
    <span
      className={clsx(
        "inline-flex shrink-0 items-center justify-center rounded-full font-extrabold tabular-nums shadow-xs select-none transition-opacity",
        sizeClass,
        ballColorClass(number),
        dimmed && "opacity-35",
        matched &&
          "ring-2 ring-[var(--text-primary)] ring-offset-2 ring-offset-[var(--bg-surface)]",
        bonus && "ring-2 ring-[#FBC400] ring-offset-2 ring-offset-[var(--bg-surface)]",
      )}
    >
      {number}
    </span>
  );
}
