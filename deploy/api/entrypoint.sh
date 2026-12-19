#!/usr/bin/env bash
set -euo pipefail

mkdir -p /data/processed /data/raw

if [ ! -f /data/processed/draws.csv ]; then
  cp /app/seed-data/processed/draws.csv /data/processed/draws.csv
fi

if [ ! -f /data/raw/baseline_mirror_1-1253.json ]; then
  cp /app/seed-data/raw/baseline_mirror_1-1253.json /data/raw/baseline_mirror_1-1253.json
fi

exec "$@"
