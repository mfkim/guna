"""Developer CLI utilities for the 구나 v2 API."""

import argparse
import asyncio
import json
from pathlib import Path

from guna_api.config import get_settings
from guna_api.db import build_async_engine, build_session_factory
from guna_api.lotto_ingest import fetch_official_draws, upsert_draws
from guna_api.main import create_app


def _cmd_export_openapi(output: Path) -> int:
    schema = create_app().openapi()
    output.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"exported OpenAPI {schema.get('openapi')} -> {output}")
    return 0


async def _sync_draws_async() -> int:
    draws = fetch_official_draws()
    cfg = get_settings()
    engine = build_async_engine(cfg.database_url)
    try:
        factory = build_session_factory(engine)
        async with factory() as session:
            count = await upsert_draws(session, draws)
    finally:
        await engine.dispose()
    latest = draws[-1] if draws else None
    latest_text = f"{latest.round} ({latest.drawn_on.isoformat()})" if latest else "none"
    print(f"synced {count} official draws -> latest round {latest_text}")
    return 0


def _cmd_sync_draws() -> int:
    return asyncio.run(_sync_draws_async())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="guna-api")
    sub = parser.add_subparsers(dest="command", required=True)

    export_p = sub.add_parser("export-openapi", help="Export OpenAPI schema JSON")
    export_p.add_argument("--output", type=Path, default=Path("openapi.json"))

    sub.add_parser("sync-draws", help="Fetch and upsert official Lotto 6/45 draws")

    args = parser.parse_args(argv)
    if args.command == "sync-draws":
        return _cmd_sync_draws()
    return _cmd_export_openapi(args.output)
