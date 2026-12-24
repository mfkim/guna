const KST_OFFSET_MS = 9 * 60 * 60 * 1000;
const DAY_MS = 24 * 60 * 60 * 1000;

export interface CountdownParts {
  days: number;
  hours: number;
  minutes: number;
  seconds: number;
  isDrawDay: boolean;
  isLiveWindow: boolean;
  targetKstLabel: string;
}

/**
 * Returns the UTC Date corresponding to the next Saturday 20:35 KST draw.
 */
export function getNextDrawDateKst(now: Date = new Date()): Date {
  const kstMs = now.getTime() + KST_OFFSET_MS;
  const kstNow = new Date(kstMs);
  const dayOfWeek = kstNow.getUTCDay(); // 0=Sun ... 6=Sat

  let daysUntilSat = (6 - dayOfWeek + 7) % 7;
  const candidateKst = new Date(
    Date.UTC(kstNow.getUTCFullYear(), kstNow.getUTCMonth(), kstNow.getUTCDate(), 20, 35, 0),
  );
  candidateKst.setUTCDate(candidateKst.getUTCDate() + daysUntilSat);

  if (candidateKst.getTime() <= kstMs) {
    daysUntilSat += 7;
    candidateKst.setUTCDate(candidateKst.getUTCDate() + 7);
  }
  return new Date(candidateKst.getTime() - KST_OFFSET_MS);
}

export function formatCountdownParts(now: Date = new Date()): CountdownParts {
  const target = getNextDrawDateKst(now);
  const diffMs = Math.max(0, target.getTime() - now.getTime());
  const totalSeconds = Math.floor(diffMs / 1000);
  const days = Math.floor(totalSeconds / 86_400);
  const hours = Math.floor((totalSeconds % 86_400) / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;

  const kstNow = new Date(now.getTime() + KST_OFFSET_MS);
  const isDrawDay = kstNow.getUTCDay() === 6;
  const kstMinuteOfDay = kstNow.getUTCHours() * 60 + kstNow.getUTCMinutes();
  const isLiveWindow =
    isDrawDay && kstMinuteOfDay >= 20 * 60 + 25 && kstMinuteOfDay <= 20 * 60 + 55;

  const kstTarget = new Date(target.getTime() + KST_OFFSET_MS);
  const month = kstTarget.getUTCMonth() + 1;
  const date = kstTarget.getUTCDate();
  const targetKstLabel = `${month}월 ${date}일(토) 20:35`;

  return {
    days,
    hours,
    minutes,
    seconds,
    isDrawDay,
    isLiveWindow,
    targetKstLabel,
  };
}

export function getKstTodayIso(now: Date = new Date()): string {
  const kst = new Date(now.getTime() + KST_OFFSET_MS);
  const y = kst.getUTCFullYear();
  const m = String(kst.getUTCMonth() + 1).padStart(2, "0");
  const d = String(kst.getUTCDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function computeDaysUntil(
  deadlineIso: string | null,
  now: Date = new Date(),
): number | null {
  if (!deadlineIso) return null;
  const todayIso = getKstTodayIso(now);
  const [ty, tm, td] = todayIso.split("-").map(Number);
  const [dy, dm, dd] = deadlineIso.split("-").map(Number);
  if (!ty || !tm || !td || !dy || !dm || !dd) return null;
  const todayUtc = Date.UTC(ty, tm - 1, td);
  const deadlineUtc = Date.UTC(dy, dm - 1, dd);
  return Math.round((deadlineUtc - todayUtc) / DAY_MS);
}

export function estimateAfterTaxPrize(grossKrw: number, ticketCostKrw = 1000): number {
  if (grossKrw <= 0) return 0;
  if (grossKrw <= 2_000_000) return grossKrw;
  const taxable = Math.max(0, grossKrw - ticketCostKrw);
  const lower = Math.min(taxable, 300_000_000);
  const upper = Math.max(0, taxable - 300_000_000);
  const tax = Math.floor((lower * 22) / 100) + Math.floor((upper * 33) / 100);
  return grossKrw - tax;
}
