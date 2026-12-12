import json
from datetime import date

import pytest

from lotto.ingest.sources import ParseError, parse_mirror, parse_official
from lotto.models import Draw
from tests.conftest import make_history, mirror_json, official_json


def test_official_roundtrip_and_sorting() -> None:
    history = make_history(5)
    payload = json.loads(official_json(list(reversed(history))))
    assert parse_official(payload) == history


@pytest.mark.parametrize("raw_date", ["20021207", "2002-12-07", "2002.12.07", 20021207])
def test_official_accepts_several_date_formats(raw_date: object) -> None:
    row = {"ltEpsd": "1", "ltRflYmd": raw_date, "bnsWnNo": "16"}
    row.update({f"tm{i}WnNo": str(n) for i, n in enumerate((40, 37, 33, 29, 23, 10), start=1)})
    assert parse_official({"data": {"list": [row]}}) == [
        Draw(1, date(2002, 12, 7), (10, 23, 29, 33, 37, 40), 16)
    ]


def _official_row() -> dict[str, object]:
    row: dict[str, object] = {"ltEpsd": 1, "ltRflYmd": "20021207", "bnsWnNo": 16}
    row.update({f"tm{i}WnNo": n for i, n in enumerate((10, 23, 29, 33, 37, 40), start=1)})
    return row


@pytest.mark.parametrize(
    ("payload", "needle"),
    [
        ([], "not a JSON object"),
        ({}, "data.list"),
        ({"data": {"list": []}}, "data.list"),
        ({"data": {"list": ["x"]}}, "not an object"),
    ],
)
def test_official_structural_errors(payload: object, needle: str) -> None:
    with pytest.raises(ParseError, match=needle):
        parse_official(payload)


def test_official_missing_field_wrong_type_and_bad_date() -> None:
    row = _official_row()
    del row["tm3WnNo"]
    with pytest.raises(ParseError, match="missing field 'tm3WnNo'"):
        parse_official({"data": {"list": [row]}})

    for bad in (True, [1], "abc"):
        row = _official_row()
        row["bnsWnNo"] = bad
        with pytest.raises(ParseError, match="expected integer"):
            parse_official({"data": {"list": [row]}})

    row = _official_row()
    row["ltRflYmd"] = "soon"
    with pytest.raises(ParseError, match="unrecognised date"):
        parse_official({"data": {"list": [row]}})


def test_mirror_roundtrip_and_sorting() -> None:
    history = make_history(5)
    payload = json.loads(mirror_json(list(reversed(history))))
    assert parse_mirror(payload) == history


@pytest.mark.parametrize(
    ("payload", "needle"),
    [
        ([], "not a JSON object"),
        ({"schema": 2}, "unsupported schema"),
        ({"schema": 1, "fields": ["round"]}, "unexpected fields"),
        ({"schema": 1, "fields": ["round", "date", "numbers", "bonus"], "draws": []}, "draws"),
        (
            {"schema": 1, "fields": ["round", "date", "numbers", "bonus"], "draws": [[1]]},
            "malformed",
        ),
        (
            {
                "schema": 1,
                "fields": ["round", "date", "numbers", "bonus"],
                "draws": [[1, "2002-12-07", "nope", 3]],
            },
            "numbers is not a list",
        ),
    ],
)
def test_mirror_errors(payload: object, needle: str) -> None:
    with pytest.raises(ParseError, match=needle):
        parse_mirror(payload)
