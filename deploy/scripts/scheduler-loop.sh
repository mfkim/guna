#!/usr/bin/env bash
set -euo pipefail

export TZ="Asia/Seoul"
last_slot=""

trap 'echo "[scheduler] shutting down"; exit 0' TERM INT

echo "[scheduler] started (TZ=$TZ); weekly sync scheduled Sat 21:05 & 21:30 KST"

while true; do
  dow="$(date +%u)"
  hm="$(date +%H:%M)"
  slot="$(date +%Y-%m-%d-%H%M)"

  if [ "$dow" = "6" ] && { [ "$hm" = "21:05" ] || [ "$hm" = "21:30" ]; } && [ "$slot" != "$last_slot" ]; then
    last_slot="$slot"
    echo "[scheduler] triggering weekly-sync for slot $slot"
    if ! /app/scripts/weekly-sync.sh; then
      echo "[scheduler] weekly-sync failed for slot $slot; will keep running" >&2
    fi
  fi

  sleep 30
done
