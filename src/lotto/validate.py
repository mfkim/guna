"""Data-quality rules. Nothing is written to disk unless these all pass."""

from collections import Counter
from collections.abc import Sequence
from datetime import date

from lotto.models import (
    FIRST_ROUND,
    MAX_NUMBER,
    MIN_NUMBER,
    NUMBERS_PER_DRAW,
    Draw,
    scheduled_date,
)

SATURDAY = 5


class ValidationFailed(ValueError):  # noqa: N818
    """Raised when data violates one or more quality rules."""

    def __init__(self, issues: Sequence[str]) -> None:
        self.issues = tuple(issues)
        shown = "; ".join(self.issues[:5])
        extra = f" (+{len(self.issues) - 5} more)" if len(self.issues) > 5 else ""
        super().__init__(f"{len(self.issues)} validation issue(s): {shown}{extra}")


def check_draw(draw: Draw, *, today: date | None = None) -> list[str]:
    """Return human-readable issues for a single draw (empty list = valid)."""
    tag = f"round {draw.round}"
    issues: list[str] = []

    if draw.round < FIRST_ROUND:
        issues.append(f"{tag}: round number must be >= {FIRST_ROUND}")
    if len(draw.numbers) != NUMBERS_PER_DRAW:
        issues.append(f"{tag}: expected {NUMBERS_PER_DRAW} numbers, got {len(draw.numbers)}")
    for n in (*draw.numbers, draw.bonus):
        if not MIN_NUMBER <= n <= MAX_NUMBER:
            issues.append(f"{tag}: number {n} outside {MIN_NUMBER}-{MAX_NUMBER}")
    if len(set(draw.numbers)) != len(draw.numbers):
        issues.append(f"{tag}: duplicate main numbers {draw.numbers}")
    if draw.bonus in draw.numbers:
        issues.append(f"{tag}: bonus {draw.bonus} also appears among main numbers")
    if tuple(sorted(draw.numbers)) != draw.numbers:
        issues.append(f"{tag}: main numbers are not in ascending order {draw.numbers}")
    if draw.drawn_on.weekday() != SATURDAY:
        issues.append(f"{tag}: {draw.drawn_on} is not a Saturday")
    if draw.round >= FIRST_ROUND and draw.drawn_on != scheduled_date(draw.round):
        issues.append(f"{tag}: date {draw.drawn_on} != scheduled {scheduled_date(draw.round)}")
    if today is not None and draw.drawn_on > today:
        issues.append(f"{tag}: date {draw.drawn_on} is in the future (today={today})")
    return issues


def check_history(draws: Sequence[Draw], *, today: date | None = None) -> list[str]:
    """Validate a full history: per-draw rules + contiguity from round 1, no duplicates."""
    if not draws:
        return ["history is empty"]

    issues: list[str] = []
    for draw in draws:
        issues.extend(check_draw(draw, today=today))

    rounds = [d.round for d in draws]
    issues.extend(
        f"round {r} appears {c} times" for r, c in sorted(Counter(rounds).items()) if c > 1
    )
    if rounds != sorted(rounds):
        issues.append("rounds are not in ascending order")
    missing = sorted(set(range(FIRST_ROUND, max(rounds) + 1)) - set(rounds))
    if missing:
        preview = ", ".join(map(str, missing[:10]))
        issues.append(f"missing rounds: {preview}{' ...' if len(missing) > 10 else ''}")
    return issues


def reconcile(existing: Sequence[Draw], fresh: Sequence[Draw]) -> list[str]:
    """Compare previously stored history against freshly fetched data.

    Past results never change, so any disagreement means a bad source or a schema drift.
    """
    fresh_by_round = {d.round: d for d in fresh}
    issues: list[str] = []
    for old in existing:
        new = fresh_by_round.get(old.round)
        if new is None:
            issues.append(f"round {old.round} disappeared from fetched data")
        elif new != old:
            issues.append(f"round {old.round} differs: stored={old} fetched={new}")
    return issues


def ensure_valid(draws: Sequence[Draw], *, today: date | None = None) -> None:
    issues = check_history(draws, today=today)
    if issues:
        raise ValidationFailed(issues)
