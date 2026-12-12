import json
from collections.abc import Callable
from datetime import date
from pathlib import Path

import httpx
import pytest

from lotto.ingest.pipeline import DRAWS_CSV, SNAPSHOT_DIR, run_ingest
from lotto.ingest.sources import (
    FetchError,
    IngestError,
    build_client,
    fetch_history,
    fetch_source,
)
from lotto.ingest.store import read_csv, write_csv
from tests.conftest import (
    NOW,
    TODAY,
    json_response,
    make_history,
    mirror_json,
    official_json,
    routed_client,
)

HISTORY = make_history(30)


def _html() -> httpx.Response:
    return httpx.Response(200, content=b"<html>wait in line</html>")


def _redirect() -> httpx.Response:
    return httpx.Response(302, headers={"location": "https://www.dhlottery.co.kr/"})


def _server_error() -> httpx.Response:
    return httpx.Response(500)


def _ok_official() -> httpx.Response:
    return json_response(official_json(HISTORY))


def _ok_mirror() -> httpx.Response:
    return json_response(mirror_json(HISTORY))


def test_official_success_writes_csv_snapshot_and_manifest(tmp_path: Path) -> None:
    client = routed_client(_ok_official, _server_error)
    report = run_ingest(client, data_dir=tmp_path, today=TODAY, now=NOW)

    assert report.source == "official"
    assert report.total_rounds == 30
    assert report.new_rounds == tuple(range(1, 31))
    assert read_csv(tmp_path / DRAWS_CSV) == HISTORY
    assert report.snapshot is not None
    assert report.snapshot.read_bytes() == official_json(HISTORY)
    assert (tmp_path / SNAPSHOT_DIR / "manifest.jsonl").exists()


@pytest.mark.parametrize("broken_official", [_html, _redirect, _server_error])
def test_falls_back_to_mirror_when_official_is_unusable(
    tmp_path: Path, broken_official: Callable[[], httpx.Response]
) -> None:
    client = routed_client(broken_official, _ok_mirror)
    report = run_ingest(client, data_dir=tmp_path, today=TODAY, now=NOW)
    assert report.source == "mirror"
    assert read_csv(tmp_path / DRAWS_CSV) == HISTORY


def test_falls_back_when_official_returns_only_recent_rounds(tmp_path: Path) -> None:
    partial = json_response(official_json(HISTORY[-10:]))
    client = routed_client(lambda: partial, _ok_mirror)
    report = run_ingest(client, data_dir=tmp_path, today=TODAY, now=NOW)
    assert report.source == "mirror"


def test_falls_back_when_official_schema_changed(tmp_path: Path) -> None:
    drifted = json_response(json.dumps({"result": []}).encode())
    client = routed_client(lambda: drifted, _ok_mirror)
    assert run_ingest(client, data_dir=tmp_path, today=TODAY, now=NOW).source == "mirror"


def test_network_error_is_wrapped(tmp_path: Path) -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    client = httpx.Client(transport=httpx.MockTransport(boom))
    with pytest.raises(FetchError, match="request failed"):
        fetch_source(client, "official", now=NOW)
    with pytest.raises(IngestError, match="no usable source"):
        run_ingest(client, data_dir=tmp_path, today=TODAY, now=NOW)


def test_all_sources_failing_leaves_existing_csv_untouched(tmp_path: Path) -> None:
    csv_path = tmp_path / DRAWS_CSV
    write_csv(HISTORY[:20], csv_path)
    before = csv_path.read_bytes()

    client = routed_client(_html, _server_error)
    with pytest.raises(IngestError, match="no usable source"):
        run_ingest(client, data_dir=tmp_path, today=TODAY, now=NOW)
    assert csv_path.read_bytes() == before


def test_contradicting_history_is_rejected_and_not_written(tmp_path: Path) -> None:
    csv_path = tmp_path / DRAWS_CSV
    tampered = [*HISTORY[:4], HISTORY[5].__class__(5, HISTORY[4].drawn_on, (1, 2, 3, 4, 5, 6), 7)]
    write_csv(tampered, csv_path)
    before = csv_path.read_bytes()

    client = routed_client(_ok_official, _ok_mirror)
    with pytest.raises(IngestError, match="contradicts stored history"):
        run_ingest(client, data_dir=tmp_path, today=TODAY, now=NOW)
    assert csv_path.read_bytes() == before
    assert not (tmp_path / SNAPSHOT_DIR).exists()


def test_incremental_run_adds_only_new_rounds_and_second_run_is_noop(tmp_path: Path) -> None:
    write_csv(HISTORY[:28], tmp_path / DRAWS_CSV)
    client = routed_client(_ok_official, _server_error)

    first = run_ingest(client, data_dir=tmp_path, today=TODAY, now=NOW)
    assert first.new_rounds == (29, 30)

    second = run_ingest(client, data_dir=tmp_path, today=TODAY, now=NOW)
    assert second.new_rounds == ()
    assert second.snapshot is None
    assert second.total_rounds == 30
    manifest = (tmp_path / SNAPSHOT_DIR / "manifest.jsonl").read_text(encoding="utf-8")
    assert len(manifest.splitlines()) == 1  # no snapshot churn when nothing changed


def test_single_source_mode_does_not_fall_back(tmp_path: Path) -> None:
    client = routed_client(_html, _ok_mirror)
    with pytest.raises(IngestError):
        run_ingest(client, data_dir=tmp_path, today=TODAY, now=NOW, sources=("official",))
    assert fetch_history(client, today=TODAY, now=NOW, sources=("mirror",)).source == "mirror"


def test_future_dated_rounds_are_rejected(tmp_path: Path) -> None:
    client = routed_client(_ok_official, _ok_mirror)
    with pytest.raises(IngestError, match="future"):
        run_ingest(client, data_dir=tmp_path, today=date(2003, 1, 1), now=NOW)


def test_build_client_does_not_follow_redirects_and_sends_referer() -> None:
    with build_client() as client:
        assert client.follow_redirects is False
        assert client.headers["referer"] == "https://www.dhlottery.co.kr/lt645/result"
        assert "Mozilla" in client.headers["user-agent"]
