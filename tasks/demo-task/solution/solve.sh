#!/usr/bin/env bash
set -euo pipefail

mkdir -p "$(dirname "/app/output/answer.json")"

cat > "/app/output/answer.json" <<'JSON'
{
  "task": "demo-task",
  "status": "ok",
  "answer": {
    "summary": "Reference answer placeholder for demo-task.",
    "confidence": 1.0
  }
}
JSON
