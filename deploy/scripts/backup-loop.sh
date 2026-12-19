#!/usr/bin/env bash
set -euo pipefail

export TZ="Asia/Seoul"
BACKUP_DIR="/backups"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"

trap 'echo "[backup] shutting down"; exit 0' TERM INT

mkdir -p "$BACKUP_DIR"

run_backup() {
  local ts target tmp
  ts="$(date +%Y%m%d_%H%M%S)"
  target="${BACKUP_DIR}/guna_${ts}.sql.gz"
  tmp="${target}.tmp"

  echo "[backup] starting pg_dump -> ${target}"
  if pg_dump -h db -U "$POSTGRES_USER" -d "$POSTGRES_DB" | gzip > "$tmp"; then
    mv "$tmp" "$target"
    echo "[backup] completed ${target}"
  else
    rm -f "$tmp"
    echo "[backup] pg_dump failed" >&2
    return 1
  fi

  find "$BACKUP_DIR" -name 'guna_*.sql.gz' -type f -mtime +"$RETENTION_DAYS" -delete
}

if [ -z "$(find "$BACKUP_DIR" -maxdepth 1 -name 'guna_*.sql.gz' -print -quit)" ]; then
  run_backup || echo "[backup] initial backup failed; will retry on schedule" >&2
fi

last_day=""
echo "[backup] scheduler started (TZ=$TZ, daily 04:00 KST, retention=${RETENTION_DAYS}d)"

while true; do
  hm="$(date +%H:%M)"
  today="$(date +%Y-%m-%d)"

  if [ "$hm" = "04:00" ] && [ "$today" != "$last_day" ]; then
    last_day="$today"
    run_backup || echo "[backup] scheduled backup failed for ${today}" >&2
  fi

  sleep 30
done
