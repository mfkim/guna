from datetime import date

import pytest

from lotto.models import Draw
from lotto.scoring import rank

DRAW = Draw(1253, date(2026, 12, 5), (6, 12, 16, 20, 32, 41), 18)


@pytest.mark.parametrize(
    ("game", "expected"),
    [
        ([6, 12, 16, 20, 32, 41], 1),
        ([6, 12, 16, 20, 32, 18], 2),  # five + bonus
        ([6, 12, 16, 20, 32, 45], 3),  # five, no bonus
        ([6, 12, 16, 20, 1, 2], 4),
        ([6, 12, 16, 1, 2, 3], 5),
        ([6, 12, 1, 2, 3, 4], None),
        ([6, 12, 16, 1, 2, 18], 5),  # bonus never helps below five matches
        ([1, 2, 3, 4, 5, 7], None),
    ],
)
def test_rank(game: list[int], expected: int | None) -> None:
    assert rank(game, DRAW) == expected
