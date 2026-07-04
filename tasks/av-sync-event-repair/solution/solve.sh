#!/bin/bash
# Canonical oracle: write the analysis JSON (the primary, graded deliverable), and
# also ship the golden repaired clip for the small optional media-sanity bonus.
set -euo pipefail
mkdir -p /app/output
cp /solution/sync_events.json /app/output/sync_events.json
cp /solution/output.mp4 /app/output/output.mp4
