"""Official Donghaeng Lottery 6/45 draw ingestion into PostgreSQL 18."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime

import httpx
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from guna_api.models import DrawRow

OFFICIAL_URL = "https://www.dhlottery.co.kr/lt645/selectPstLt645Info.do?srchLtEpsd=all"
OFFICIAL_REFERER = "https://www.dhlottery.co.kr/lt645/result"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36"
)
_DATE_FORMATS = ("%Y%m%d", "%Y-%m-%d", "%Y.%m.%d")
_UPSERT_CHUNK_SIZE = 500


class IngestError(RuntimeError):
    """Raised when official draw payload fetch or validation fails."""


@dataclass(frozen=True, slots=True)
class OfficialDrawData:
    """Validated official draw and prize breakdown ready for DB upsert."""

    round: int
    drawn_on: date
    numbers: tuple[int, int, int, int, int, int]
    bonus: int
    first_prize_amount: int | None
    first_winners: int | None
    second_prize_amount: int | None
    third_prize_amount: int | None
    total_sales: int | None


def _as_int(value: object, where: str) -> int:
    if isinstance(value, bool):
        raise IngestError(f"{where}: boolean is not a valid integer")
    try:
        return int(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise IngestError(f"{where}: invalid integer {value!r}") from exc


def _as_optional_int(value: object, where: str) -> int | None:
    if value is None or str(value).strip() == "":
        return None
    return _as_int(value, where)


def _as_date(value: object, where: str) -> date:
    text = str(value).strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise IngestError(f"{where}: unrecognised date {value!r}")


def _require(row: Mapping[str, object], key: str, where: str) -> object:
    if key not in row:
        raise IngestError(f"{where}: missing field {key!r}")
    return row[key]


def parse_official_draws(payload: object) -> list[OfficialDrawData]:
    """Parse ``selectPstLt645Info.do`` JSON payload and validate contiguous rounds."""
    if not isinstance(payload, Mapping):
        raise IngestError("official payload is not a JSON object")
    data = payload.get("data")
    rows = data.get("list") if isinstance(data, Mapping) else None
    if not isinstance(rows, list) or not rows:
        raise IngestError("official payload data.list is missing or empty")

    draws: list[OfficialDrawData] = []
    for index, row in enumerate(rows):
        where = f"row {index}"
        if not isinstance(row, Mapping):
            raise IngestError(f"{where}: not an object")

        round_no = _as_int(_require(row, "ltEpsd", where), f"{where}.ltEpsd")
        drawn_on = _as_date(_require(row, "ltRflYmd", where), f"{where}.ltRflYmd")
        nums = sorted(
            _as_int(_require(row, f"tm{k}WnNo", where), f"{where}.tm{k}WnNo") for k in range(1, 7)
        )
        bonus = _as_int(_require(row, "bnsWnNo", where), f"{where}.bnsWnNo")
        if len(set(nums)) != 6 or any(n < 1 or n > 45 for n in nums) or not (1 <= bonus <= 45):
            raise IngestError(f"{where}: invalid lotto numbers {nums} + {bonus}")
        if bonus in nums:
            raise IngestError(f"{where}: bonus {bonus} duplicates winning numbers {nums}")

        draws.append(
            OfficialDrawData(
                round=round_no,
                drawn_on=drawn_on,
                numbers=(nums[0], nums[1], nums[2], nums[3], nums[4], nums[5]),
                bonus=bonus,
                first_prize_amount=_as_optional_int(row.get("rnk1WnAmt"), f"{where}.rnk1WnAmt"),
                first_winners=_as_optional_int(row.get("rnk1WnNope"), f"{where}.rnk1WnNope"),
                second_prize_amount=_as_optional_int(row.get("rnk2WnAmt"), f"{where}.rnk2WnAmt"),
                third_prize_amount=_as_optional_int(row.get("rnk3WnAmt"), f"{where}.rnk3WnAmt"),
                total_sales=_as_optional_int(
                    row.get("wholEpsdSumNtslAmt"), f"{where}.wholEpsdSumNtslAmt"
                ),
            )
        )

    draws.sort(key=lambda d: d.round)
    expected = list(range(1, len(draws) + 1))
    actual = [d.round for d in draws]
    if actual != expected:
        raise IngestError("official rounds are not contiguous starting at 1")
    return draws


def fetch_official_draws(
    *,
    timeout: float = 30.0,
    client: httpx.Client | None = None,
) -> list[OfficialDrawData]:
    """Fetch complete draw history from the official Donghaeng Lottery endpoint."""
    owns_client = client is None
    http = (
        client
        if client is not None
        else httpx.Client(
            headers={
                "User-Agent": USER_AGENT,
                "Referer": OFFICIAL_REFERER,
                "Accept": "application/json",
            },
            timeout=timeout,
            follow_redirects=False,
        )
    )
    try:
        response = http.get(OFFICIAL_URL)
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise IngestError(f"failed to fetch official draws: {exc}") from exc
    finally:
        if owns_client:
            http.close()

    return parse_official_draws(payload)


async def upsert_draws(session: AsyncSession, draws: Sequence[OfficialDrawData]) -> int:
    """Idempotently upsert official draws into PostgreSQL ``draws`` table."""
    if not draws:
        return 0

    for start in range(0, len(draws), _UPSERT_CHUNK_SIZE):
        chunk = draws[start : start + _UPSERT_CHUNK_SIZE]
        values = [
            {
                "round": d.round,
                "drawn_on": d.drawn_on,
                "n1": d.numbers[0],
                "n2": d.numbers[1],
                "n3": d.numbers[2],
                "n4": d.numbers[3],
                "n5": d.numbers[4],
                "n6": d.numbers[5],
                "bonus": d.bonus,
                "first_prize_amount": d.first_prize_amount,
                "first_winners": d.first_winners,
                "second_prize_amount": d.second_prize_amount,
                "third_prize_amount": d.third_prize_amount,
                "total_sales": d.total_sales,
            }
            for d in chunk
        ]
        stmt = pg_insert(DrawRow).values(values)
        stmt = stmt.on_conflict_do_update(
            index_elements=[DrawRow.round],
            set_={
                "drawn_on": stmt.excluded.drawn_on,
                "n1": stmt.excluded.n1,
                "n2": stmt.excluded.n2,
                "n3": stmt.excluded.n3,
                "n4": stmt.excluded.n4,
                "n5": stmt.excluded.n5,
                "n6": stmt.excluded.n6,
                "bonus": stmt.excluded.bonus,
                "first_prize_amount": stmt.excluded.first_prize_amount,
                "first_winners": stmt.excluded.first_winners,
                "second_prize_amount": stmt.excluded.second_prize_amount,
                "third_prize_amount": stmt.excluded.third_prize_amount,
                "total_sales": stmt.excluded.total_sales,
            },
        )
        await session.execute(stmt)

    await session.commit()
    return len(draws)
