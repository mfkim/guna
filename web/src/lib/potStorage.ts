export interface RecentPotItem {
  inviteCode: string;
  title: string;
  round: number;
  visitedAt: string;
}

const STORAGE_KEY = "guna_recent_pots";
const MAX_RECENT_POTS = 10;

export function loadRecentPots(): RecentPotItem[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter(
        (item): item is RecentPotItem =>
          typeof item === "object" &&
          item !== null &&
          typeof (item as RecentPotItem).inviteCode === "string" &&
          typeof (item as RecentPotItem).title === "string" &&
          typeof (item as RecentPotItem).round === "number" &&
          typeof (item as RecentPotItem).visitedAt === "string",
      )
      .slice(0, MAX_RECENT_POTS);
  } catch {
    return [];
  }
}

export function saveRecentPot(entry: {
  inviteCode: string;
  title: string;
  round: number;
}): RecentPotItem[] {
  const code = entry.inviteCode.trim().toUpperCase();
  const next: RecentPotItem[] = [
    {
      inviteCode: code,
      title: entry.title,
      round: entry.round,
      visitedAt: new Date().toISOString(),
    },
    ...loadRecentPots().filter((p) => p.inviteCode !== code),
  ].slice(0, MAX_RECENT_POTS);

  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // Ignore storage quota / privacy mode failures.
    }
  }
  return next;
}

export function buildPotShareUrl(inviteCode: string, origin?: string): string {
  const base =
    origin ?? (typeof window !== "undefined" ? window.location.origin : "https://guna.kr");
  return `${base}/?pot=${encodeURIComponent(inviteCode.trim().toUpperCase())}`;
}

export function buildPotShareMessage(
  pot: { inviteCode: string; title: string; round: number; entryCount: number },
  shareUrl: string,
): string {
  return [
    `[구나 로또 팟] ${pot.title}`,
    `제 ${pot.round}회 · 현재 ${pot.entryCount}게임 참여 중`,
    `초대 코드: ${pot.inviteCode}`,
    `참여 링크: ${shareUrl}`,
  ].join("\n");
}
