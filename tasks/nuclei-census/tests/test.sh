#!/bin/bash
set -euo pipefail
OUTPUT=$(python3 /tests/test_outputs.py 2>&1)
echo "$OUTPUT"
SCORE=$(echo "$OUTPUT" | grep -oE 'Final score: [0-9]+\.[0-9]+' | tail -1 | grep -oE '[0-9]+\.[0-9]+')
mkdir -p /logs/verifier
echo "${SCORE:-0.0}" > /logs/verifier/reward.txt
echo "Score: ${SCORE:-0.0}"
cp -r /app/output /logs/verifier/output 2>/dev/null || true
