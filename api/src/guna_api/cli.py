"""Developer CLI utilities for the 구나 v2 API."""

import argparse
import json
from pathlib import Path

from guna_api.main import create_app


def _cmd_export_openapi(output: Path) -> int:
    schema = create_app().openapi()
    output.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"exported OpenAPI {schema.get('openapi')} -> {output}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="guna-api")
    sub = parser.add_subparsers(dest="command", required=True)

    export_p = sub.add_parser("export-openapi", help="Export OpenAPI schema JSON")
    export_p.add_argument("--output", type=Path, default=Path("openapi.json"))

    args = parser.parse_args(argv)
    return _cmd_export_openapi(args.output)
