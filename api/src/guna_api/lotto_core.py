"""Pure-Python Lotto 6/45 QR parser, scorer, tax calculator, and slim number picker."""

import hashlib
import re
import secrets
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Literal
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

from guna_api.models import DrawRow

MIN_NUMBER = 1
MAX_NUMBER = 45
NUMBERS_PER_GAME = 6
MAX_GAMES_PER_TICKET = 5
GAME_LABELS: tuple[str, ...] = ("A", "B", "C", "D", "E")

FIRST_DRAW_DATE = date(2002, 12, 7)
KST = ZoneInfo("Asia/Seoul")
DRAW_TIME_KST = time(20, 35, 0)

TAX_FREE_THRESHOLD_KRW = 2_000_000
HIGH_TAX_THRESHOLD_KRW = 300_000_000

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

type PurchaseType = Literal["auto", "manual", "semi_auto"]
type TicketStatus = Literal["pending", "won", "lost"]
type PickStyle = Literal["balanced", "high", "random"]

_MODE_MAP: dict[str, PurchaseType] = {
    "q": "auto",
    "m": "manual",
    "s": "semi_auto",
}
_PAYLOAD_HEAD_RE = re.compile(r"^(\d{1,5})([qmsQMS].*)$")
_GAME_BLOCK_RE = re.compile(r"^([qmsQMS])(\d{12})")
_CSPRNG = secrets.SystemRandom()


class QrParseError(ValueError):
    """Raised when a QR URL or raw payload is malformed or from an untrusted host."""


@dataclass(frozen=True, slots=True)
class ParsedTicketGame:
    """One 6-number game parsed from a QR payload or manual submission."""

    game_label: str
    purchase_type: PurchaseType
    numbers: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class ParsedQrTicket:
    """Validated Donghaeng Lottery QR ticket with SHA-256 fingerprint."""

    round: int
    games: tuple[ParsedTicketGame, ...]
    tr_code: str | None
    has_tr_code: bool
    ticket_fingerprint: str
    canonical_payload: str


@dataclass(frozen=True, slots=True)
class ScoredTicketGame:
    """Per-game scoring and Korean after-tax payout breakdown."""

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


@dataclass(frozen=True, slots=True)
class PickGame:
    """Single recommended 6-number game with lightweight summary metadata."""

    game_label: str
    numbers: tuple[int, ...]
    high_count: int
    sum_value: int
    odd_count: int
    summary: str


def ticket_price_krw(round_no: int) -> int:
    """Return official per-game price (2,000 KRW up to round 87, 1,000 KRW after)."""
    return 2_000 if round_no <= 87 else 1_000


def scheduled_draw_date(round_no: int) -> date:
    """Return scheduled Saturday draw date for ``round_no``."""
    return FIRST_DRAW_DATE + timedelta(days=7 * (round_no - 1))


def next_draw_info(now: datetime | None = None) -> tuple[int, datetime]:
    """Return ``(next_round, next_draw_at_kst)`` based on current KST time."""
    current = now.astimezone(KST) if now is not None else datetime.now(KST)
    days_since_first = (current.date() - FIRST_DRAW_DATE).days
    elapsed_rounds = max(0, days_since_first // 7)
    candidate_round = elapsed_rounds + 1
    candidate_dt = datetime.combine(scheduled_draw_date(candidate_round), DRAW_TIME_KST, tzinfo=KST)
    if candidate_dt <= current:
        candidate_round += 1
        candidate_dt = datetime.combine(
            scheduled_draw_date(candidate_round), DRAW_TIME_KST, tzinfo=KST
        )
    return (candidate_round, candidate_dt)


def _extract_v_param(raw: str) -> str:
    text = raw.strip()
    if not text:
        raise QrParseError("QR 코드가 비어 있습니다.")

    if "://" in text:
        parsed = urlparse(text)
        host = (parsed.hostname or "").lower()
        if parsed.scheme not in {"http", "https"} or host not in ALLOWED_QR_HOSTS:
            raise QrParseError(f"동행복권 공식 QR 주소가 아닙니다 ({host or '알 수 없음'}).")
        values = parse_qs(parsed.query).get("v")
        if not values or not values[0].strip():
            raise QrParseError("QR 주소에 복권 정보(v) 파라미터가 없습니다.")
        return values[0].strip()

    return text


def parse_dhlottery_qr(raw: str) -> ParsedQrTicket:
    """Parse and validate a Donghaeng Lottery 6/45 QR URL or raw ``v`` payload."""
    v_payload = _extract_v_param(raw)

    head_match = _PAYLOAD_HEAD_RE.match(v_payload)
    if head_match is None:
        raise QrParseError("올바른 로또 6/45 QR 형식이 아닙니다.")

    round_no = int(head_match.group(1))
    if round_no < 1:
        raise QrParseError(f"회차 번호는 1 이상이어야 합니다 ({round_no}).")

    rest = head_match.group(2)
    games: list[ParsedTicketGame] = []
    canonical_parts: list[str] = [str(round_no)]

    while rest and rest[0].lower() in _MODE_MAP:
        if len(games) >= MAX_GAMES_PER_TICKET:
            raise QrParseError("한 장의 복권에는 최대 5게임까지만 포함할 수 있습니다.")

        block_match = _GAME_BLOCK_RE.match(rest)
        if block_match is None:
            raise QrParseError("게임 번호 블록 형식이 손상되었습니다.")

        mode_char = block_match.group(1).lower()
        digits = block_match.group(2)
        nums = [int(digits[i : i + 2]) for i in range(0, 12, 2)]
        label = GAME_LABELS[len(games)]
        if any(n < MIN_NUMBER or n > MAX_NUMBER for n in nums):
            raise QrParseError(f"{label}게임 번호가 1~45 범위를 벗어났습니다.")
        if len(set(nums)) != NUMBERS_PER_GAME:
            raise QrParseError(f"{label}게임에 중복된 번호가 포함되어 있습니다.")

        ordered = tuple(sorted(nums))
        games.append(
            ParsedTicketGame(
                game_label=label,
                purchase_type=_MODE_MAP[mode_char],
                numbers=ordered,
            )
        )
        canonical_parts.append(f"{mode_char}{''.join(f'{n:02d}' for n in ordered)}")
        rest = rest[13:]

    if rest and not rest.isdigit():
        raise QrParseError("QR 코드 끝에 알 수 없는 문자가 포함되어 있습니다.")

    tr_code = rest or None
    if tr_code is not None:
        canonical_parts.append(f"tr:{tr_code}")

    canonical_payload = "|".join(canonical_parts)
    fingerprint = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()
    return ParsedQrTicket(
        round=round_no,
        games=tuple(games),
        tr_code=tr_code,
        has_tr_code=tr_code is not None,
        ticket_fingerprint=fingerprint,
        canonical_payload=canonical_payload,
    )


def score_rank(numbers: Sequence[int], winning: Sequence[int], bonus: int) -> int | None:
    """Return Lotto 6/45 prize rank (1..5) or ``None`` for losing ticket."""
    matches = len(set(numbers).intersection(winning))
    if matches == 6:
        return 1
    if matches == 5 and bonus in numbers:
        return 2
    if matches == 5:
        return 3
    if matches == 4:
        return 4
    if matches == 3:
        return 5
    return None


def calculate_prize_tax(gross_krw: int, *, ticket_cost_krw: int = 1_000) -> tuple[int, int]:
    """Return ``(tax_krw, net_krw)`` under Korean lottery tax brackets."""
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
    """Return 1-year + 1-day claim deadline for a given draw date."""
    next_year = drawn_on.year + 1
    try:
        anniversary = date(next_year, drawn_on.month, drawn_on.day)
    except ValueError:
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
    sched_date = scheduled_draw_date(round_no)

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

    winning = (
        draw_row.n1,
        draw_row.n2,
        draw_row.n3,
        draw_row.n4,
        draw_row.n5,
        draw_row.n6,
    )
    winning_set = set(winning)
    scored_games: list[ScoredTicketGame] = []
    total_gross = 0
    total_tax = 0
    total_net = 0
    best_rank: int | None = None
    win_count = 0

    for game in games:
        ordered = tuple(sorted(game.numbers))
        matched = tuple(n for n in ordered if n in winning_set)
        bonus_matched = draw_row.bonus in ordered
        prize_rank = score_rank(ordered, winning, draw_row.bonus)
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
        winning_numbers=winning,
        bonus_number=draw_row.bonus,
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


def _sample_game(style: PickStyle) -> tuple[int, ...]:
    pool = list(range(MIN_NUMBER, MAX_NUMBER + 1))
    if style == "random":
        return tuple(sorted(_CSPRNG.sample(pool, NUMBERS_PER_GAME)))

    for _ in range(120):
        candidate = tuple(sorted(_CSPRNG.sample(pool, NUMBERS_PER_GAME)))
        total = sum(candidate)
        odd_count = sum(1 for n in candidate if n % 2 == 1)
        high_count = sum(1 for n in candidate if n >= 32)
        if style == "balanced":
            low_zone = sum(1 for n in candidate if n <= 15)
            mid_zone = sum(1 for n in candidate if 16 <= n <= 30)
            high_zone = sum(1 for n in candidate if n >= 31)
            if (
                105 <= total <= 175
                and 2 <= odd_count <= 4
                and low_zone >= 1
                and mid_zone >= 1
                and high_zone >= 1
            ):
                return candidate
        else:  # style == "high"
            if high_count >= 3 and 140 <= total <= 210:
                return candidate

    return tuple(sorted(_CSPRNG.sample(pool, NUMBERS_PER_GAME)))


def _style_summary(style: PickStyle) -> str:
    if style == "balanced":
        return "구간·홀짝 균형 조합"
    if style == "high":
        return "생일(1~31) 쏠림 회피 · 고번호 중심"
    return "완전 무작위 조합"


def generate_picks(style: PickStyle = "balanced", count: int = 5) -> list[PickGame]:
    """Generate 1..5 unique recommended games using OS CSPRNG (``secrets``)."""
    clamped = max(1, min(MAX_GAMES_PER_TICKET, count))
    seen: set[tuple[int, ...]] = set()
    results: list[PickGame] = []
    summary = _style_summary(style)

    while len(results) < clamped:
        nums = _sample_game(style)
        if nums in seen:
            continue
        seen.add(nums)
        results.append(
            PickGame(
                game_label=GAME_LABELS[len(results)],
                numbers=nums,
                high_count=sum(1 for n in nums if n >= 32),
                sum_value=sum(nums),
                odd_count=sum(1 for n in nums if n % 2 == 1),
                summary=summary,
            )
        )
    return results
