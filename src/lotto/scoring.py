"""Score picked games against a draw using Korean Lotto 6/45 prize ranks."""

from collections.abc import Collection

from lotto.models import Draw

RANK_BY_MATCHES = {6: 1, 4: 4, 3: 5}


def rank(game: Collection[int], draw: Draw) -> int | None:
    """Return the prize rank 1-5, or None for no prize.

    1st: 6 matches. 2nd: 5 matches + bonus. 3rd: 5. 4th: 4. 5th: 3.
    """
    matches = len(set(game) & set(draw.numbers))
    if matches == 5:
        return 2 if draw.bonus in game else 3
    return RANK_BY_MATCHES.get(matches)
