#!/usr/bin/env bash
set -euo pipefail

mkdir -p /workspace
cp /solution/workflow.ows /workspace/workflow.ows
cp /solution/ranked.csv /workspace/ranked.csv
cp /solution/predictions.csv /workspace/predictions.csv
cp /solution/scatter.png /workspace/scatter.png
