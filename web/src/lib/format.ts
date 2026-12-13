export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined) {
    return "—";
  }
  return new Intl.NumberFormat("ko-KR").format(value);
}

export function formatKrw(value: number | null | undefined): string {
  if (value === null || value === undefined) {
    return "—";
  }
  return `${new Intl.NumberFormat("ko-KR").format(Math.round(value))}원`;
}

export function formatCompactKrw(value: number | null | undefined): string {
  if (value === null || value === undefined) {
    return "—";
  }
  const eok = value / 100_000_000;
  if (Math.abs(eok) >= 1) {
    return `${eok.toFixed(eok >= 100 ? 0 : 1)}억원`;
  }
  const man = value / 10_000;
  if (Math.abs(man) >= 1) {
    return `${man.toFixed(0)}만원`;
  }
  return `${new Intl.NumberFormat("ko-KR").format(Math.round(value))}원`;
}

export function formatPct(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined) {
    return "—";
  }
  return `${value.toFixed(digits)}%`;
}

export function formatPValue(value: number): string {
  if (value < 0.0001) {
    return "< 0.0001";
  }
  return value.toFixed(4);
}

export const FEATURE_WEIGHT_LABELS: Record<string, string> = {
  low_month_count: "1~12월 번호 개수",
  birthday_count: "1~31일 생일 번호",
  span: "번호 범위 (Max−Min)",
  consecutive_pairs: "연속번호 쌍",
  sum_deviation: "합계 평균(138) 이탈",
  same_last_digit_pairs: "끝수 중복 쌍",
  slip_col_max: "OMR 세로줄 최대 밀집",
};

export const STRATEGY_LABELS: Record<string, string> = {
  random: "균등 랜덤 (Baseline)",
  hot: "역대 최다 출현 (Hot)",
  cold: "역대 최소 출현 (Cold)",
  recent_hot: "최근 단기 과열 (Recent Hot)",
  structural: "구조적 필터 (합계·홀짝)",
};

export const PURCHASE_TYPE_LABELS: Record<string, string> = {
  auto: "자동",
  manual: "수동",
  semi_auto: "반자동",
  unknown: "미분류",
};

export function ballZoneColor(n: number): string {
  if (n <= 10) return "#f59e0b";
  if (n <= 20) return "#0ea5e9";
  if (n <= 30) return "#f43f5e";
  if (n <= 40) return "#64748b";
  return "#10b981";
}
