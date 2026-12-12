from dataclasses import replace
from datetime import date

import pytest

from lotto.models import Draw, scheduled_date
from lotto.validate import ValidationFailed, check_draw, check_history, ensure_valid, reconcile
from tests.conftest import make_history

GOOD = Draw(1, date(2002, 12, 7), (10, 23, 29, 33, 37, 40), 16)


def test_valid_draw_has_no_issues() -> None:
    assert check_draw(GOOD) == []


@pytest.mark.parametrize(
    ("draw", "needle"),
    [
        (replace(GOOD, numbers=(10, 23, 29, 33, 37)), "expected 6 numbers"),
        (replace(GOOD, numbers=(10, 23, 29, 33, 37, 46)), "outside 1-45"),
        (replace(GOOD, numbers=(0, 23, 29, 33, 37, 40)), "outside 1-45"),
        (replace(GOOD, bonus=46), "outside 1-45"),
        (replace(GOOD, numbers=(10, 10, 29, 33, 37, 40)), "duplicate"),
        (replace(GOOD, bonus=10), "bonus 10 also appears"),
        (replace(GOOD, numbers=(40, 37, 33, 29, 23, 10)), "not in ascending order"),
        (replace(GOOD, drawn_on=date(2002, 12, 8)), "not a Saturday"),
        (replace(GOOD, drawn_on=date(2002, 12, 14)), "!= scheduled"),
        (replace(GOOD, round=0), "must be >= 1"),
    ],
)
def test_single_draw_violations_are_reported(draw: Draw, needle: str) -> None:
    assert any(needle in issue for issue in check_draw(draw))


def test_future_draw_is_rejected_only_when_today_given() -> None:
    draw = make_history(3)[-1]
    assert check_draw(draw) == []
    assert any("future" in i for i in check_draw(draw, today=date(2002, 12, 1)))


def test_valid_history_passes() -> None:
    assert check_history(make_history(50)) == []
    ensure_valid(make_history(50))


def test_empty_history_is_invalid() -> None:
    assert check_history([]) == ["history is empty"]


def test_missing_and_duplicate_and_unordered_rounds_are_detected() -> None:
    history = make_history(20)
    gap = [d for d in history if d.round != 7]
    assert any("missing rounds: 7" in i for i in check_history(gap))

    dup = [*history, history[3]]
    issues = check_history(dup)
    assert any("round 4 appears 2 times" in i for i in issues)
    assert any("not in ascending order" in i for i in issues)


def test_many_missing_rounds_are_abbreviated() -> None:
    history = [d for d in make_history(40) if d.round in (1, 40)]
    assert any(i.endswith("...") for i in check_history(history))


def test_history_not_starting_at_round_one_is_invalid() -> None:
    history = make_history(10)[2:]
    assert any("missing rounds: 1, 2" in i for i in check_history(history))


def test_ensure_valid_raises_with_issue_list() -> None:
    history = make_history(10)
    broken = [*history[:4], replace(history[4], bonus=history[4].numbers[0]), *history[5:]]
    with pytest.raises(ValidationFailed) as info:
        ensure_valid(broken)
    assert info.value.issues
    assert "validation issue" in str(info.value)


def test_validation_failed_truncates_long_messages() -> None:
    err = ValidationFailed([f"issue {i}" for i in range(9)])
    assert "(+4 more)" in str(err)


def test_reconcile_detects_changed_and_missing_rounds() -> None:
    stored = make_history(10)
    assert reconcile(stored, stored) == []
    assert reconcile(stored[:5], stored) == []  # fresh may have more rounds

    changed = [*stored[:3], replace(stored[3], bonus=(stored[3].bonus % 45) + 1), *stored[4:]]
    assert any("round 4 differs" in i for i in reconcile(stored, changed))
    assert any("round 10 disappeared" in i for i in reconcile(stored, stored[:9]))


def test_scheduled_date_helper_matches_draw_dates() -> None:
    assert all(d.drawn_on == scheduled_date(d.round) for d in make_history(30))
