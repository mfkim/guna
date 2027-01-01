export function formatKrw(amount: number): string {
  return `${amount.toLocaleString("ko-KR")}원`;
}

export function formatCompactKrw(amount: number): string {
  const abs = Math.abs(amount);
  const sign = amount < 0 ? "-" : "";
  if (abs >= 100_000_000) {
    const eok = abs / 100_000_000;
    return `${sign}${eok >= 10 ? eok.toFixed(1) : eok.toFixed(2).replace(/\.?0+$/, "")}억 원`;
  }
  if (abs >= 10_000) {
    const man = Math.round(abs / 10_000);
    return `${sign}${man.toLocaleString("ko-KR")}만 원`;
  }
  return `${sign}${abs.toLocaleString("ko-KR")}원`;
}

export function formatDateKr(isoDate: string): string {
  const parsed = new Date(isoDate.length === 10 ? `${isoDate}T00:00:00+09:00` : isoDate);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return `${parsed.getFullYear()}.${String(parsed.getMonth() + 1).padStart(2, "0")}.${String(parsed.getDate()).padStart(2, "0")}`;
}

export function daysUntil(isoDate: string, nowMs: number = Date.now()): number {
  const target = new Date(isoDate.length === 10 ? `${isoDate}T23:59:59+09:00` : isoDate);
  const diff = target.getTime() - nowMs;
  return Math.ceil(diff / (1000 * 60 * 60 * 24));
}

export function formatCountdown(targetIso: string, nowMs: number): string {
  const targetMs = new Date(targetIso).getTime();
  const diffSec = Math.max(0, Math.floor((targetMs - nowMs) / 1000));
  const days = Math.floor(diffSec / 86400);
  const hours = Math.floor((diffSec % 86400) / 3600);
  const mins = Math.floor((diffSec % 3600) / 60);
  const secs = diffSec % 60;
  const hh = String(hours).padStart(2, "0");
  const mm = String(mins).padStart(2, "0");
  const ss = String(secs).padStart(2, "0");
  return days > 0 ? `D-${days} · ${hh}:${mm}:${ss}` : `${hh}:${mm}:${ss}`;
}

export function sourceLabel(source: "qr" | "pick" | "manual"): string {
  if (source === "qr") return "QR 인증";
  if (source === "pick") return "추천 저장";
  return "직접 입력";
}

export function purchaseTypeLabel(type: "auto" | "manual" | "semi_auto"): string {
  if (type === "auto") return "자동";
  if (type === "semi_auto") return "반자동";
  return "수동";
}
