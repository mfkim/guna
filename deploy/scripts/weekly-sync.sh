#!/usr/bin/env bash
set -euo pipefail

DATA_DIR="${DATA_DIR:-/data}"
API_BASE_URL="${API_BASE_URL:-}"

echo "[weekly-sync] $(date -Iseconds) starting sync..."

guna ingest --source official --data-dir "$DATA_DIR"
guna db load --data-dir "$DATA_DIR"
guna db verify

if ! guna prizes sync; then
  echo "[weekly-sync] warning: prizes sync failed; continuing" >&2
fi

if ! guna retailers sync --recent 2; then
  echo "[weekly-sync] warning: retailers sync failed; continuing" >&2
fi

if [ -n "$API_BASE_URL" ]; then
  curl -sf -X POST "${API_BASE_URL%/}/api/v1/analytics/snapshots/refresh"
  echo ""
else
  echo "[weekly-sync] API_BASE_URL not set; skipping snapshot refresh"
fi

echo "[weekly-sync] $(date -Iseconds) sync completed."
