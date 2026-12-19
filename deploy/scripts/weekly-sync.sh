#!/usr/bin/env bash
set -euo pipefail

DATA_DIR="${DATA_DIR:-/data}"
API_INTERNAL_URL="${API_INTERNAL_URL:-http://api:8000}"

echo "[weekly-sync] $(date -Iseconds) starting sync..."

lotto ingest --data-dir "$DATA_DIR"
lotto db load --data-dir "$DATA_DIR"
lotto db verify

if ! lotto prizes sync; then
  echo "[weekly-sync] warning: prizes sync failed; continuing" >&2
fi

if ! lotto retailers sync --recent 2; then
  echo "[weekly-sync] warning: retailers sync failed; continuing" >&2
fi

curl -sf -X POST "${API_INTERNAL_URL}/api/v1/analytics/snapshots/refresh"
echo ""
echo "[weekly-sync] $(date -Iseconds) sync completed."
