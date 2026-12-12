"""Data sources: the official dhlottery JSON endpoint and a public mirror fallback.

The legacy ``common.do?method=getLottoNumber`` endpoint no longer returns JSON (it
redirects to the home page), so it is intentionally not supported.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime

import httpx

from lotto.models import Draw
from lotto.validate import check_history

OFFICIAL_URL = "https://www.dhlottery.co.kr/lt645/selectPstLt645Info.do?srchLtEpsd=all"
OFFICIAL_REFERER = "https://www.dhlottery.co.kr/lt645/result"
MIRROR_URL = "https://raw.githubusercontent.com/jinhom6225/lotto-results/main/docs/lotto_v1.json"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/130 Safari/537.36"
)

_DATE_FORMATS = ("%Y%m%d", "%Y-%m-%d", "%Y.%m.%d")
_MIRROR_FIELDS = ["round", "date", "numbers", "bonus"]


class ParseError(ValueError):
    """The payload does not have the expected shape (schema drift or an error page)."""


class FetchError(RuntimeError):
    """A source could not be reached or did not return usable JSON."""


class IngestError(RuntimeError):
    """No source produced a history that passes validation."""


@dataclass(frozen=True, slots=True)
class FetchResult:
    source: str
    url: str
    fetched_at: datetime
    raw: bytes
    draws: list[Draw]


def _as_int(value: object, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int | str):
        raise ParseError(f"{where}: expected integer, got {value!r}")
    try:
        return int(value)
    except ValueError as exc:
        raise ParseError(f"{where}: expected integer, got {value!r}") from exc


def _as_date(value: object, where: str) -> date:
    text = str(value).strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ParseError(f"{where}: unrecognised date {value!r}")


def _require(row: Mapping[str, object], key: str, where: str) -> object:
    if key not in row:
        raise ParseError(f"{where}: missing field {key!r}")
    return row[key]


def parse_official(payload: object) -> list[Draw]:
    """Parse ``selectPstLt645Info.do`` JSON (``data.list`` with ltEpsd/ltRflYmd/tmNWnNo/bnsWnNo)."""
    if not isinstance(payload, Mapping):
        raise ParseError("official: payload is not a JSON object")
    data = payload.get("data")
    rows = data.get("list") if isinstance(data, Mapping) else None
    if not isinstance(rows, list) or not rows:
        raise ParseError("official: data.list is missing or empty")

    draws: list[Draw] = []
    for index, row in enumerate(rows):
        where = f"official row {index}"
        if not isinstance(row, Mapping):
            raise ParseError(f"{where}: not an object")
        numbers = tuple(
            sorted(
                _as_int(_require(row, f"tm{k}WnNo", where), f"{where}.tm{k}WnNo")
                for k in range(1, 7)
            )
        )
        draws.append(
            Draw(
                round=_as_int(_require(row, "ltEpsd", where), f"{where}.ltEpsd"),
                drawn_on=_as_date(_require(row, "ltRflYmd", where), f"{where}.ltRflYmd"),
                numbers=numbers,
                bonus=_as_int(_require(row, "bnsWnNo", where), f"{where}.bnsWnNo"),
            )
        )
    return sorted(draws, key=lambda d: d.round)


def parse_mirror(payload: object) -> list[Draw]:
    """Parse the ``lotto_v1.json`` mirror (schema 1: [round, date, numbers, bonus, ...])."""
    if not isinstance(payload, Mapping):
        raise ParseError("mirror: payload is not a JSON object")
    if payload.get("schema") != 1:
        raise ParseError(f"mirror: unsupported schema {payload.get('schema')!r}")
    fields = payload.get("fields")
    if not isinstance(fields, list) or fields[: len(_MIRROR_FIELDS)] != _MIRROR_FIELDS:
        raise ParseError(f"mirror: unexpected fields {fields!r}")
    rows = payload.get("draws")
    if not isinstance(rows, list) or not rows:
        raise ParseError("mirror: draws is missing or empty")

    draws: list[Draw] = []
    for index, row in enumerate(rows):
        where = f"mirror row {index}"
        if not isinstance(row, list) or len(row) < len(_MIRROR_FIELDS):
            raise ParseError(f"{where}: malformed row")
        raw_numbers = row[2]
        if not isinstance(raw_numbers, list):
            raise ParseError(f"{where}: numbers is not a list")
        draws.append(
            Draw(
                round=_as_int(row[0], f"{where}.round"),
                drawn_on=_as_date(row[1], f"{where}.date"),
                numbers=tuple(sorted(_as_int(n, f"{where}.numbers") for n in raw_numbers)),
                bonus=_as_int(row[3], f"{where}.bonus"),
            )
        )
    return sorted(draws, key=lambda d: d.round)


def build_client(
    *, timeout: float = 20.0, transport: httpx.BaseTransport | None = None
) -> httpx.Client:
    """HTTP client with browser-like headers. Redirects are NOT followed (old API -> homepage)."""
    return httpx.Client(
        headers={
            "User-Agent": USER_AGENT,
            "Referer": OFFICIAL_REFERER,
            "Accept": "application/json",
        },
        timeout=timeout,
        transport=transport if transport is not None else httpx.HTTPTransport(retries=3),
        follow_redirects=False,
    )


def _get_json(client: httpx.Client, url: str, source: str) -> tuple[bytes, object]:
    try:
        response = client.get(url)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise FetchError(f"{source}: request failed: {exc}") from exc
    raw = response.content
    try:
        return raw, json.loads(raw)
    except ValueError as exc:
        raise FetchError(f"{source}: response is not JSON (blocked or maintenance page?)") from exc


_SOURCES = {
    "official": (OFFICIAL_URL, parse_official),
    "mirror": (MIRROR_URL, parse_mirror),
}


def fetch_source(client: httpx.Client, name: str, *, now: datetime) -> FetchResult:
    url, parser = _SOURCES[name]
    raw, payload = _get_json(client, url, name)
    return FetchResult(source=name, url=url, fetched_at=now, raw=raw, draws=parser(payload))


def fetch_history(
    client: httpx.Client,
    *,
    today: date,
    now: datetime,
    sources: Sequence[str] = ("official", "mirror"),
) -> FetchResult:
    """Return the first source whose full history passes validation; otherwise raise."""
    errors: list[str] = []
    for name in sources:
        try:
            result = fetch_source(client, name, now=now)
        except (FetchError, ParseError) as exc:
            errors.append(str(exc))
            continue
        issues = check_history(result.draws, today=today)
        if issues:
            errors.append(f"{name}: failed validation: {'; '.join(issues[:3])}")
            continue
        return result
    raise IngestError("no usable source -> " + " | ".join(errors))
