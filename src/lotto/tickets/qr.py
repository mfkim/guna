"""Donghaeng Lottery 6/45 QR parser, scorer, and Korean tax payout calculator."""

import hashlib
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal
from urllib.parse import parse_qs, urlparse

from lotto.db.models import DrawRow
from lotto.models import MAX_NUMBER, MIN_NUMBER, NUMBERS_PER_DRAW, PurchaseType, scheduled_date
from lotto.recommend.anticrowding import ticket_price_krw
from lotto.scoring import rank as score_rank

TAX_FREE_THRESHOLD_KRW = 2_000_000
HIGH_TAX_THRESHOLD_KRW = 300_000_000
MAX_GAMES_PER_TICKET = 5

FIXED_PRIZE_BY_RANK: dict[int, int] = {
    4: 50_000,
    5: 5_000,
}

ESTIMATED_PRIZE_BY_RANK: dict[int, int] = {
    1: 2_000_000_000,
    2: 55_000_000,
    3: 1_500_000,
}

ALLOWED_QR_HOSTS: frozenset[str] = frozenset(
    {
        "m.dhlottery.co.kr",
        "www.dhlottery.co.kr",
        "dhlottery.co.kr",
        "qr.nlotto.co.kr",
        "m.nlotto.co.kr",
    }
)

_MODE_MAP: dict[str, PurchaseType] = {
    "q": "auto",
    "m": "manual",
    "s": "semi_auto",
}

_PAYLOAD_HEAD_RE = re.compile(r"^(\d{1,5})([qmsQMS].*)$")
_GAME_BLOCK_RE = re.compile(r"^([qmsQMS])(\d{12})")
_GAME_LABELS = ("A", "B", "C", "D", "E")

type TicketStatus = Literal["pending", "won", "lost"]


class QrParseError(ValueError):
    """Raised when a QR URL or raw payload is malformed or from an untrusted host."""


@dataclass(frozen=True, slots=True)
class ParsedTicketGame:
    """One 6-number game parsed from a ticket QR or manual submission."""

    game_label: str
    purchase_type: PurchaseType
    numbers: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class ParsedQrTicket:
    """Validated QR ticket with canonical fingerprint for duplicate detection."""

    round: int
    games: tuple[ParsedTicketGame, ...]
    tr_code: str | None
    has_tr_code: bool
    ticket_fingerprint: str
    canonical_payload: str


@dataclass(frozen=True, slots=True)
class ScoredTicketGame:
    """Per-game scoring and payout breakdown."""

    game_label: str
    purchase_type: PurchaseType
    numbers: tuple[int, ...]
    matched_numbers: tuple[int, ...]
    bonus_matched: bool
    rank: int | None
    result_label: str
    gross_prize_krw: int
    tax_krw: int
    net_prize_krw: int
    prize_is_estimated: bool


@dataclass(frozen=True, slots=True)
class TicketCheckResult:
    """Complete ticket evaluation result for pending, winning, or losing tickets."""

    round: int
    status: TicketStatus
    drawn_on: date | None
    scheduled_draw_date: date
    claim_deadline: date | None
    winning_numbers: tuple[int, ...] | None
    bonus_number: int | None
    ticket_fingerprint: str | None
    has_tr_code: bool
    total_cost_krw: int
    total_gross_prize_krw: int
    total_tax_krw: int
    total_net_prize_krw: int
    best_rank: int | None
    win_count: int
    games: tuple[ScoredTicketGame, ...]


def _extract_v_param(raw: str) -> str:
    text = raw.strip()
    if not text:
        msg = "QR payload is empty."
        raise QrParseError(msg)

    if "://" in text:
        parsed = urlparse(text)
        host = (parsed.hostname or "").lower()
        if parsed.scheme not in {"http", "https"} or host not in ALLOWED_QR_HOSTS:
            msg = f"Unsupported QR host: {host or 'unknown'}."
            raise QrParseError(msg)
        values = parse_qs(parsed.query).get("v")
        if not values or not values[0].strip():
            msg = "QR URL is missing the 'v' parameter."
            raise QrParseError(msg)
        return values[0].strip()

    return text


def _build_fingerprint(canonical_payload: str) -> str:
    return hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()


def parse_dhlottery_qr(raw: str) -> ParsedQrTicket:
    """Parse and validate a Donghaeng Lottery 6/45 QR URL or raw ``v`` payload."""
    v_payload = _extract_v_param(raw)

    head_match = _PAYLOAD_HEAD_RE.match(v_payload)
    if head_match is None:
        msg = "Invalid QR payload format: expected round digits followed by game codes."
        raise QrParseError(msg)

    round_no = int(head_match.group(1))
    if round_no < 1:
        msg = f"Round must be >= 1, got {round_no}."
        raise QrParseError(msg)

    rest = head_match.group(2)
    games: list[ParsedTicketGame] = []
    canonical_parts: list[str] = [str(round_no)]

    while rest and rest[0].lower() in _MODE_MAP:
        if len(games) >= MAX_GAMES_PER_TICKET:
            msg = f"A single ticket cannot contain more than {MAX_GAMES_PER_TICKET} games."
            raise QrParseError(msg)

        block_match = _GAME_BLOCK_RE.match(rest)
        if block_match is None:
            msg = f"Malformed game block near '{rest[:16]}'."
            raise QrParseError(msg)

        mode_char = block_match.group(1).lower()
        digits = block_match.group(2)
        nums = [int(digits[i : i + 2]) for i in range(0, 12, 2)]
        if any(n < MIN_NUMBER or n > MAX_NUMBER for n in nums):
            msg = f"Game {_GAME_LABELS[len(games)]} has number out of range 1..45: {nums}."
            raise QrParseError(msg)
        if len(set(nums)) != NUMBERS_PER_DRAW:
            msg = f"Game {_GAME_LABELS[len(games)]} contains duplicate numbers: {nums}."
            raise QrParseError(msg)

        ordered = tuple(sorted(nums))
        games.append(
            ParsedTicketGame(
                game_label=_GAME_LABELS[len(games)],
                purchase_type=_MODE_MAP[mode_char],
                numbers=ordered,
            )
        )
        canonical_parts.append(f"{mode_char}{''.join(f'{n:02d}' for n in ordered)}")
        rest = rest[13:]

    if not games:
        msg = "QR payload contains no valid games."
        raise QrParseError(msg)

    if rest and not rest.isdigit():
        msg = f"Unexpected trailing characters in QR payload: '{rest}'."
        raise QrParseError(msg)

    tr_code = rest or None
    if tr_code is not None:
        canonical_parts.append(f"tr:{tr_code}")

    canonical_payload = "|".join(canonical_parts)
    fingerprint = _build_fingerprint(canonical_payload)
    return ParsedQrTicket(
        round=round_no,
        games=tuple(games),
        tr_code=tr_code,
        has_tr_code=tr_code is not None,
        ticket_fingerprint=fingerprint,
        canonical_payload=canonical_payload,
    )


def calculate_prize_tax(gross_krw: int, *, ticket_cost_krw: int = 1_000) -> tuple[int, int]:
    """Return ``(tax_krw, net_krw)`` under Korean lottery tax brackets.

    - <= 2,000,000 KRW: tax-free.
    - > 2,000,000 KRW: taxable base is ``gross_krw - ticket_cost_krw``;
      22% up to 300,000,000 KRW, 33% above 300,000,000 KRW.
    """
    if gross_krw <= 0:
        return (0, 0)
    if gross_krw <= TAX_FREE_THRESHOLD_KRW:
        return (0, gross_krw)

    taxable = max(0, gross_krw - ticket_cost_krw)
    lower_band = min(taxable, HIGH_TAX_THRESHOLD_KRW)
    upper_band = max(0, taxable - HIGH_TAX_THRESHOLD_KRW)
    tax = (lower_band * 22) // 100 + (upper_band * 33) // 100
    return (tax, gross_krw - tax)


def claim_deadline_for_draw(drawn_on: date) -> date:
    """Return the 1-year + 1-day claim deadline for a given draw date."""
    next_year = drawn_on.year + 1
    try:
        anniversary = date(next_year, drawn_on.month, drawn_on.day)
    except ValueError:
        # Feb 29 in a leap year maps to Feb 28 of the following non-leap year.
        anniversary = date(next_year, 2, 28)
    return anniversary + timedelta(days=1)


def _prize_for_rank(prize_rank: int | None, draw_row: DrawRow) -> tuple[int, bool]:
    if prize_rank is None:
        return (0, False)
    if prize_rank in FIXED_PRIZE_BY_RANK:
        return (FIXED_PRIZE_BY_RANK[prize_rank], False)

    variable_map: dict[int, int | None] = {
        1: draw_row.first_prize_amount,
        2: draw_row.second_prize_amount,
        3: draw_row.third_prize_amount,
    }
    actual = variable_map.get(prize_rank)
    if actual is not None:
        return (actual, False)
    return (ESTIMATED_PRIZE_BY_RANK[prize_rank], True)


def score_ticket_games(
    round_no: int,
    games: Sequence[ParsedTicketGame],
    draw_row: DrawRow | None,
    *,
    ticket_fingerprint: str | None = None,
    has_tr_code: bool = False,
) -> TicketCheckResult:
    """Score parsed ticket games against ``draw_row`` (or mark pending if undrawn)."""
    unit_price = ticket_price_krw(round_no)
    total_cost = unit_price * len(games)
    sched_date = scheduled_date(round_no)

    if draw_row is None:
        pending_games = tuple(
            ScoredTicketGame(
                game_label=g.game_label,
                purchase_type=g.purchase_type,
                numbers=tuple(sorted(g.numbers)),
                matched_numbers=(),
                bonus_matched=False,
                rank=None,
                result_label="추첨 대기",
                gross_prize_krw=0,
                tax_krw=0,
                net_prize_krw=0,
                prize_is_estimated=False,
            )
            for g in games
        )
        return TicketCheckResult(
            round=round_no,
            status="pending",
            drawn_on=None,
            scheduled_draw_date=sched_date,
            claim_deadline=None,
            winning_numbers=None,
            bonus_number=None,
            ticket_fingerprint=ticket_fingerprint,
            has_tr_code=has_tr_code,
            total_cost_krw=total_cost,
            total_gross_prize_krw=0,
            total_tax_krw=0,
            total_net_prize_krw=0,
            best_rank=None,
            win_count=0,
            games=pending_games,
        )

    draw = draw_row.to_domain()
    winning_set = set(draw.numbers)
    scored_games: list[ScoredTicketGame] = []
    total_gross = 0
    total_tax = 0
    total_net = 0
    best_rank: int | None = None
    win_count = 0

    for game in games:
        ordered = tuple(sorted(game.numbers))
        matched = tuple(n for n in ordered if n in winning_set)
        bonus_matched = draw.bonus in ordered
        prize_rank = score_rank(ordered, draw)
        gross, estimated = _prize_for_rank(prize_rank, draw_row)
        tax, net = calculate_prize_tax(gross, ticket_cost_krw=unit_price)

        if prize_rank is not None:
            win_count += 1
            best_rank = prize_rank if best_rank is None else min(best_rank, prize_rank)
            label = f"{prize_rank}등 당첨"
        else:
            label = "낙첨"

        total_gross += gross
        total_tax += tax
        total_net += net
        scored_games.append(
            ScoredTicketGame(
                game_label=game.game_label,
                purchase_type=game.purchase_type,
                numbers=ordered,
                matched_numbers=matched,
                bonus_matched=bonus_matched,
                rank=prize_rank,
                result_label=label,
                gross_prize_krw=gross,
                tax_krw=tax,
                net_prize_krw=net,
                prize_is_estimated=estimated,
            )
        )

    status: TicketStatus = "won" if win_count > 0 else "lost"
    return TicketCheckResult(
        round=round_no,
        status=status,
        drawn_on=draw_row.drawn_on,
        scheduled_draw_date=sched_date,
        claim_deadline=claim_deadline_for_draw(draw_row.drawn_on),
        winning_numbers=draw.numbers,
        bonus_number=draw.bonus,
        ticket_fingerprint=ticket_fingerprint,
        has_tr_code=has_tr_code,
        total_cost_krw=total_cost,
        total_gross_prize_krw=total_gross,
        total_tax_krw=total_tax,
        total_net_prize_krw=total_net,
        best_rank=best_rank,
        win_count=win_count,
        games=tuple(scored_games),
    )
