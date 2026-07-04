#!/usr/bin/env bash
set -euo pipefail

mkdir -p "$(dirname "/app/output/sync_events.json")"

cat > "/app/output/sync_events.json" <<'JSON'
{
  "task": "av-sync-lite",
  "status": "ok",
  "answer": {
    "summary": "Reference answer placeholder for av-sync-lite.",
    "confidence": 1.0
  }
}
JSON
