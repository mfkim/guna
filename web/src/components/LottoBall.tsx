import { clsx } from "clsx";

export interface LottoBallProps {
  number: number;
  size?: "xs" | "sm" | "md" | "lg";
  isBonus?: boolean;
  muted?: boolean;
  matched?: boolean;
}

function getBallTone(n: number): string {
  if (n <= 10) {
    return "bg-ball-yellow text-[#191F28] ring-amber-400/50";
  }
  if (n <= 20) {
    return "bg-ball-blue text-white ring-sky-400/50";
  }
  if (n <= 30) {
    return "bg-ball-red text-white ring-rose-400/50";
  }
  if (n <= 40) {
    return "bg-ball-gray text-white ring-slate-400/50";
  }
  return "bg-ball-green text-white ring-emerald-400/50";
}

const SIZE_STYLES: Record<NonNullable<LottoBallProps["size"]>, string> = {
  xs: "h-6 w-6 text-[11px]",
  sm: "h-7 w-7 text-xs",
  md: "h-9 w-9 text-sm",
  lg: "h-11 w-11 text-base",
};

export function LottoBall({
  number,
  size = "md",
  isBonus = false,
  muted = false,
  matched = false,
}: LottoBallProps) {
  return (
    <span
      aria-label={isBonus ? `보너스 번호 ${number}` : `번호 ${number}`}
      className={clsx(
        "lotto-ball inline-flex shrink-0 items-center justify-center rounded-full font-sans font-extrabold tabular-nums shadow-sm ring-1 transition-transform duration-150",
        SIZE_STYLES[size],
        getBallTone(number),
        isBonus && "ring-2 ring-offset-2 ring-offset-[var(--ball-offset)]",
        matched && "scale-105 ring-2 ring-offset-1 ring-offset-[var(--ball-offset)]",
        muted && "opacity-35 grayscale",
      )}
    >
      {number}
    </span>
  );
}
