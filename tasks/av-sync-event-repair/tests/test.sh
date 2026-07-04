#!/bin/bash
# Run the deterministic grader, persist the reward + a full score breakdown.
set -uo pipefail
mkdir -p /logs/verifier/artifacts

OUTPUT=$(python3 /tests/test_outputs.py 2>&1)
echo "$OUTPUT" | tee /logs/verifier/test-stdout.txt

SCORE=$(echo "$OUTPUT" | sed -n 's/^Score: //p' | tail -1)
echo "${SCORE:-0.0}" > /logs/verifier/reward.txt
echo "Score: ${SCORE:-0.0}"

# The breakdown is written by the grader to:
#   /logs/verifier/artifacts/sync_score_breakdown.json
cp -r /app/output /logs/verifier/output 2>/dev/null || true
