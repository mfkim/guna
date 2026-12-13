import { clsx } from "clsx";

export interface LottoBallProps {
  number: number;
  size?: "sm" | "md" | "lg";
  isBonus?: boolean;
  muted?: boolean;
}

function getBallTone(n: number): string {
  if (n <= 10) {
    return "bg-ball-yellow text-slate-950 ring-amber-300/70 shadow-amber-500/20";
  }
  if (n <= 20) {
    return "bg-ball-blue text-white ring-sky-300/70 shadow-sky-500/25";
  }
  if (n <= 30) {
    return "bg-ball-red text-white ring-rose-300/70 shadow-rose-500/25";
  }
  if (n <= 40) {
    return "bg-ball-gray text-white ring-slate-400/60 shadow-slate-500/20";
  }
  return "bg-ball-green text-white ring-emerald-300/70 shadow-emerald-500/25";
}

const SIZE_STYLES: Record<NonNullable<LottoBallProps["size"]>, string> = {
  sm: "h-7 w-7 text-xs",
  md: "h-9 w-9 text-sm",
  lg: "h-11 w-11 text-base",
};

export function LottoBall({ number, size = "md", isBonus = false, muted = false }: LottoBallProps) {
  return (
    <span
      aria-label={isBonus ? `보너스 번호 ${number}` : `번호 ${number}`}
      className={clsx(
        "lotto-ball inline-flex shrink-0 items-center justify-center rounded-full font-mono font-bold tabular-nums shadow-md ring-1 transition-transform duration-150",
        SIZE_STYLES[size],
        getBallTone(number),
        isBonus && "ring-2 ring-offset-2 ring-offset-slate-950",
        muted && "opacity-40 grayscale",
      )}
    >
      {number}
    </span>
  );
}
