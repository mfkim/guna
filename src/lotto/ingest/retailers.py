"""Fetch and parse official prize statistics and winning retailer records."""

import json
from collections import Counter
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor

import httpx

from lotto.ingest.sources import OFFICIAL_URL, FetchError, ParseError, _as_int, _require
from lotto.models import (
    ONLINE_RETAILER_ID,
    RETAILER_START_ROUND,
    DrawPrize,
    PurchaseType,
    Retailer,
    WinningRetailerEvent,
)

RETAILER_URL = "https://www.dhlottery.co.kr/wnprchsplcsrch/selectLtWnShp.do"
RETAILER_REFERER = "https://www.dhlottery.co.kr/wnprchsplcsrch/home"

_PURCHASE_CODE_MAP: dict[str, PurchaseType] = {
    "Q": "auto",
    "M": "manual",
    "B": "semi_auto",
}
_PURCHASE_TEXT_MAP: dict[str, PurchaseType] = {
    "자동": "auto",
    "수동": "manual",
    "반자동": "semi_auto",
}


def _clean_text(value: object) -> str | None:
    if value is None:
        return None
    normalized = " ".join(str(value).split())
    return normalized or None


def _as_optional_float(value: object, where: str) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        raise ParseError(f"{where}: expected float, got {value!r}")
    try:
        return float(value)
    except ValueError as exc:
        raise ParseError(f"{where}: expected float, got {value!r}") from exc


def _parse_purchase_type(code: object, text: object) -> PurchaseType:
    code_str = _clean_text(code)
    if code_str is not None and code_str in _PURCHASE_CODE_MAP:
        return _PURCHASE_CODE_MAP[code_str]
    text_str = _clean_text(text)
    if text_str is not None and text_str in _PURCHASE_TEXT_MAP:
        return _PURCHASE_TEXT_MAP[text_str]
    return "unknown"


def _extract_district(address: str, *, is_online: bool) -> str | None:
    if is_online:
        return None
    tokens = address.split()
    if len(tokens) < 2:
        return None
    second = tokens[1]
    if len(tokens) >= 3 and second.endswith("시") and tokens[2].endswith("구"):
        return f"{second} {tokens[2]}"
    if second.endswith(("구", "군", "시")):
        return second
    return None


def parse_official_prizes(payload: object) -> list[DrawPrize]:
    """Parse prize pool and winner breakdown from ``selectPstLt645Info.do``."""
    if not isinstance(payload, Mapping):
        raise ParseError("official prizes: payload is not a JSON object")
    data = payload.get("data")
    rows = data.get("list") if isinstance(data, Mapping) else None
    if not isinstance(rows, list) or not rows:
        raise ParseError("official prizes: data.list is missing or empty")

    prizes: list[DrawPrize] = []
    for idx, row in enumerate(rows):
        where = f"official prizes row {idx}"
        if not isinstance(row, Mapping):
            raise ParseError(f"{where}: not an object")
        round_no = _as_int(_require(row, "ltEpsd", where), f"{where}.ltEpsd")
        first_winners = _as_int(_require(row, "rnk1WnNope", where), f"{where}.rnk1WnNope")

        if round_no >= RETAILER_START_ROUND:
            auto_w: int | None = _as_int(row.get("winType1", 0), f"{where}.winType1")
            manual_w: int | None = _as_int(row.get("winType2", 0), f"{where}.winType2")
            semi_w: int | None = _as_int(row.get("winType3", 0), f"{where}.winType3")
        else:
            auto_w = manual_w = semi_w = None

        prizes.append(
            DrawPrize(
                round=round_no,
                total_sales_amount=_as_int(
                    _require(row, "wholEpsdSumNtslAmt", where),
                    f"{where}.wholEpsdSumNtslAmt",
                ),
                first_winners=first_winners,
                first_prize_amount=_as_int(
                    _require(row, "rnk1WnAmt", where),
                    f"{where}.rnk1WnAmt",
                ),
                first_auto_winners=auto_w,
                first_manual_winners=manual_w,
                first_semi_auto_winners=semi_w,
                second_winners=_as_int(_require(row, "rnk2WnNope", where), f"{where}.rnk2WnNope"),
                second_prize_amount=_as_int(
                    _require(row, "rnk2WnAmt", where),
                    f"{where}.rnk2WnAmt",
                ),
                third_winners=_as_int(_require(row, "rnk3WnNope", where), f"{where}.rnk3WnNope"),
                third_prize_amount=_as_int(
                    _require(row, "rnk3WnAmt", where),
                    f"{where}.rnk3WnAmt",
                ),
                fourth_winners=_as_int(_require(row, "rnk4WnNope", where), f"{where}.rnk4WnNope"),
                fifth_winners=_as_int(_require(row, "rnk5WnNope", where), f"{where}.rnk5WnNope"),
            )
        )
    return sorted(prizes, key=lambda p: p.round)


def fetch_official_prizes(client: httpx.Client) -> list[DrawPrize]:
    """Fetch complete prize history from the official dhlottery endpoint."""
    try:
        response = client.get(OFFICIAL_URL)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise FetchError(f"official prizes: request failed: {exc}") from exc
    try:
        payload = json.loads(response.content)
    except ValueError as exc:
        raise FetchError("official prizes: response is not JSON") from exc
    return parse_official_prizes(payload)


def parse_round_retailers(
    round_no: int,
    payload: object,
) -> tuple[list[Retailer], list[WinningRetailerEvent]]:
    """Parse ``selectLtWnShp.do`` response into deduplicated retailers and aggregated events."""
    if not isinstance(payload, Mapping):
        raise ParseError(f"retailers round {round_no}: payload is not a JSON object")
    data = payload.get("data")
    if data is None:
        return [], []
    if not isinstance(data, Mapping):
        raise ParseError(f"retailers round {round_no}: data is not an object")
    rows = data.get("list")
    if not rows:
        return [], []
    if not isinstance(rows, list):
        raise ParseError(f"retailers round {round_no}: data.list is not a list")

    retailers_by_id: dict[str, Retailer] = {}
    counts: Counter[tuple[int, str, PurchaseType]] = Counter()

    for idx, row in enumerate(rows):
        where = f"retailers round {round_no} row {idx}"
        if not isinstance(row, Mapping):
            raise ParseError(f"{where}: not an object")

        retailer_id = _clean_text(_require(row, "ltShpId", where))
        if retailer_id is None:
            raise ParseError(f"{where}: empty ltShpId")
        name = _clean_text(_require(row, "shpNm", where))
        if name is None:
            raise ParseError(f"{where}: empty shpNm")
        address = _clean_text(row.get("shpAddr")) or _clean_text(row.get("rdnm")) or ""
        road_address = _clean_text(row.get("rdnm"))
        region = _clean_text(row.get("region")) or "기타"
        status = _clean_text(row.get("status")) or "미상"
        is_online = retailer_id == ONLINE_RETAILER_ID or "인터넷" in name
        rank_val = _as_int(_require(row, "wnShpRnk", where), f"{where}.wnShpRnk")
        if rank_val not in (1, 2):
            raise ParseError(f"{where}: unexpected rank {rank_val}")

        purchase_type = _parse_purchase_type(row.get("atmtPsvYn"), row.get("atmtPsvYnTxt"))
        lat = _as_optional_float(row.get("shpLat"), f"{where}.shpLat")
        lon = _as_optional_float(row.get("shpLot"), f"{where}.shpLot")

        retailers_by_id[retailer_id] = Retailer(
            retailer_id=retailer_id,
            name=name,
            address=address,
            road_address=road_address,
            region=region,
            district=_extract_district(road_address or address, is_online=is_online),
            phone=_clean_text(row.get("shpTelno")),
            status=status,
            is_online=is_online,
            latitude=lat,
            longitude=lon,
        )
        counts[(rank_val, retailer_id, purchase_type)] += 1

    retailers = [retailers_by_id[rid] for rid in sorted(retailers_by_id)]
    events = [
        WinningRetailerEvent(
            round=round_no,
            rank=rank_val,
            retailer_id=rid,
            purchase_type=ptype,
            win_count=win_count,
        )
        for (rank_val, rid, ptype), win_count in sorted(counts.items())
    ]
    return retailers, events


def fetch_round_retailers(
    client: httpx.Client,
    round_no: int,
) -> tuple[list[Retailer], list[WinningRetailerEvent]]:
    """Fetch 1st and 2nd prize winning retailers for a single draw round."""
    try:
        response = client.get(
            RETAILER_URL,
            params={"srchWnShpRnk": "all", "srchLtEpsd": str(round_no), "srchShpLctn": ""},
            headers={"Referer": RETAILER_REFERER},
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise FetchError(f"retailers round {round_no}: request failed: {exc}") from exc
    try:
        payload = json.loads(response.content)
    except ValueError as exc:
        raise FetchError(f"retailers round {round_no}: response is not JSON") from exc
    return parse_round_retailers(round_no, payload)


def fetch_retailers_range(
    client: httpx.Client,
    rounds: Sequence[int],
    *,
    max_workers: int = 6,
) -> tuple[list[Retailer], list[WinningRetailerEvent]]:
    """Fetch multiple rounds and merge store metadata keeping the newest round's attributes."""
    if max_workers < 1:
        msg = f"max_workers must be >= 1, got {max_workers}"
        raise ValueError(msg)
    ordered_rounds = sorted(set(rounds))
    if not ordered_rounds:
        return [], []

    if max_workers == 1 or len(ordered_rounds) == 1:
        batches = [fetch_round_retailers(client, r) for r in ordered_rounds]
    else:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            batches = list(pool.map(lambda r: fetch_round_retailers(client, r), ordered_rounds))

    merged_retailers: dict[str, Retailer] = {}
    all_events: list[WinningRetailerEvent] = []
    for retailers, events in batches:
        for retailer in retailers:
            merged_retailers[retailer.retailer_id] = retailer
        all_events.extend(events)

    return (
        [merged_retailers[rid] for rid in sorted(merged_retailers)],
        sorted(all_events, key=lambda e: (e.round, e.rank, e.retailer_id, e.purchase_type)),
    )
