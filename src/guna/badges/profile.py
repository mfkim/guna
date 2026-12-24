"""Verified winning badge, avatar frame, and cumulative title aggregation."""

from collections.abc import Mapping
from dataclasses import dataclass

FRAME_BY_RANK: dict[int, tuple[str, str, str]] = {
    1: ("prism_diamond", "프리즘 다이아몬드 링", "👑 1등 전설"),
    2: ("violet_platinum", "바이올렛 플래티넘 링", "2등"),
    3: ("gold_glow", "골드 글로우 링", "3등"),
    4: ("sapphire_blue", "사파이어 블루 링", "4등"),
    5: ("emerald", "에메랄드 링", "5등"),
}

TITLE_TIERS: tuple[tuple[int, str, str], ...] = (
    (0, "newcomer", "도전자"),
    (1, "first_taste", "첫 손맛"),
    (3, "getting_the_hang", "감 잡았구나"),
    (10, "regular_winner", "단골 당첨러"),
    (30, "master_of_instinct", "촉의 달인"),
    (100, "legendary_hand", "전설의 손"),
)


@dataclass(frozen=True, slots=True)
class BadgeProfile:
    """Computed verified badge, frame ring, and cumulative title status."""

    best_rank: int | None
    best_rank_wins: int
    frame_code: str
    frame_label: str
    representative_badge: str | None
    compact_rank_tag: str | None
    compact_total_tag: str | None
    total_verified_wins: int
    total_verified_net_prize_krw: int
    rank_counts: dict[int, int]
    current_title_code: str
    current_title_label: str
    current_title_threshold: int
    next_title_label: str | None
    next_title_threshold: int | None
    wins_to_next_title: int
    progress_pct: float


def compute_badge_profile(
    verified_rank_counts: Mapping[int, int],
    total_verified_net_prize_krw: int = 0,
) -> BadgeProfile:
    """Compute avatar frame, compact feed tags, and title progress from QR-verified wins."""
    normalized: dict[int, int] = {
        r: max(0, int(verified_rank_counts.get(r, 0))) for r in range(1, 6)
    }
    total_wins = sum(normalized.values())

    best_rank = next((r for r in range(1, 6) if normalized[r] > 0), None)
    if best_rank is None:
        best_rank_wins = 0
        frame_code = "none"
        frame_label = "기본"
        rep_badge: str | None = None
        compact_rank_tag: str | None = None
        compact_total_tag: str | None = None
    else:
        best_rank_wins = normalized[best_rank]
        frame_code, frame_label, rep_badge = FRAME_BY_RANK[best_rank]
        if best_rank == 1:
            compact_rank_tag = f"👑 1등·{best_rank_wins}"
        else:
            compact_rank_tag = f"{best_rank}등·{best_rank_wins}"
        compact_total_tag = f"총 {total_wins}회"

    current_threshold, current_code, current_label = TITLE_TIERS[0]
    next_tier: tuple[int, str, str] | None = None
    for tier in TITLE_TIERS:
        if total_wins >= tier[0]:
            current_threshold, current_code, current_label = tier
        elif next_tier is None:
            next_tier = tier

    if next_tier is None:
        next_label: str | None = None
        next_threshold: int | None = None
        wins_to_next = 0
        progress_pct = 100.0
    else:
        next_threshold, _next_code, next_label = next_tier
        wins_to_next = next_threshold - total_wins
        span = next_threshold - current_threshold
        progress_pct = round(((total_wins - current_threshold) / span) * 100.0, 1)

    return BadgeProfile(
        best_rank=best_rank,
        best_rank_wins=best_rank_wins,
        frame_code=frame_code,
        frame_label=frame_label,
        representative_badge=rep_badge,
        compact_rank_tag=compact_rank_tag,
        compact_total_tag=compact_total_tag,
        total_verified_wins=total_wins,
        total_verified_net_prize_krw=total_verified_net_prize_krw,
        rank_counts=normalized,
        current_title_code=current_code,
        current_title_label=current_label,
        current_title_threshold=current_threshold,
        next_title_label=next_label,
        next_title_threshold=next_threshold,
        wins_to_next_title=wins_to_next,
        progress_pct=progress_pct,
    )
