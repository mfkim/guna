"""Integration and contract tests for the slim 구나 v2 FastAPI backend."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from guna_api.cli import main as cli_main
from guna_api.config import Settings, get_settings
from guna_api.errors import PROBLEM_MEDIA_TYPE
from guna_api.main import create_app


def _test_settings() -> Settings:
    base = get_settings()
    return Settings(
        database_url=base.test_database_url,
        test_database_url=base.test_database_url,
        app_env="test",
    )


def test_health_live() -> None:
    app = create_app(_test_settings())
    with TestClient(app) as client:
        res = client.get("/health/live")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert body["version"] == "2.0.0"
        assert body["env"] == "test"


def test_health_ready_connects_to_postgres_18() -> None:
    app = create_app(_test_settings())
    with TestClient(app) as client:
        res = client.get("/health/ready")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert body["database"] == "connected"
        assert body["postgres_version"].startswith("18.")


def test_health_ready_returns_problem_json_on_db_error() -> None:
    app = create_app(_test_settings())
    with (
        TestClient(app) as client,
        patch(
            "guna_api.routers.health.check_database_ready",
            new=AsyncMock(side_effect=RuntimeError("boom")),
        ),
    ):
        res = client.get("/health/ready")
        assert res.status_code == 503
        assert res.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)
        body = res.json()
        assert body["status"] == 503
        assert body["type"] == "urn:guna:error:db-unavailable"
        assert body["instance"] == "/health/ready"


def test_committed_openapi_matches_app(tmp_path: Path) -> None:
    out_file = tmp_path / "openapi.json"
    assert cli_main(["export-openapi", "--output", str(out_file)]) == 0
    generated = json.loads(out_file.read_text(encoding="utf-8"))

    committed_path = Path(__file__).resolve().parents[1] / "openapi.json"
    committed = json.loads(committed_path.read_text(encoding="utf-8"))
    assert committed == generated
