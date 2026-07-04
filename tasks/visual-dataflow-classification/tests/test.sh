#!/usr/bin/env bash
set +e

mkdir -p /logs/verifier /logs/artifacts
python3 /tests/validators/validate.py > /logs/verifier/validator.log 2>&1
status=$?
cat /logs/verifier/validator.log

python3 - "$status" <<'PY'
import json
import re
import sys
from pathlib import Path

status = int(sys.argv[1])
validator_log = Path("/logs/verifier/validator.log")
reward_txt = Path("/logs/verifier/reward.txt")
reward_json = Path("/logs/verifier/reward.json")
reward_detail_json = Path("/logs/verifier/reward_detail.json")

raw = validator_log.read_text(encoding="utf-8") if validator_log.is_file() else ""


def extract_json(text):
    # Try whole text first, then the outermost {...} block (handles library noise).
    try:
        return json.loads(text)
    except Exception:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except Exception:
            pass
    return {"checks": {}, "scores": {}, "detail": {}, "parse_error": True}


result = extract_json(raw)

checks = result.get("checks") if isinstance(result, dict) else {}
scores = result.get("scores") if isinstance(result, dict) else {}
detail = result.get("detail") if isinstance(result, dict) else {}
if not isinstance(checks, dict):
    checks = {}
if not isinstance(scores, dict):
    scores = {}
if not isinstance(detail, dict):
    detail = {}


def score_component(name, value, weight):
    try:
        normalized = max(0.0, min(1.0, float(value)))
    except Exception:
        normalized = 0.0
    return {
        "name": name,
        "passed": normalized > 0.0,
        "score": normalized,
        "weight": float(weight),
        "earned": float(weight) * normalized,
        "source": "validator.scores",
    }


components = [
    score_component("dataflow_score", scores.get("dataflow_score"), 100),
]

total_weight = sum(item["weight"] for item in components)
earned_weight = sum(item["earned"] for item in components)
deliverable_gate = bool(checks.get("workflow_exists"))
if not deliverable_gate:
    earned_weight = 0.0
reward = round(earned_weight / total_weight, 6) if total_weight else 0.0

reward_txt.write_text(f"{reward:.6f}\n", encoding="utf-8")
reward_json.write_text(json.dumps({"reward": reward}) + "\n", encoding="utf-8")
reward_detail_json.write_text(
    json.dumps(
        {
            "validator_exit": status,
            "reward": reward,
            "scoring": {
                "mode": "dataflow_score_only",
                "formula": "dataflow_score (mean of 5 independent checks)",
                "zero_reward_gate": "requires workflow.ows present and parseable as XML",
                "zero_reward_gate_passed": deliverable_gate,
                "earned_weight": round(earned_weight, 6),
                "total_weight": round(total_weight, 6),
                "failed_components": [item["name"] for item in components if not item["passed"]],
                "components": components,
            },
            "validator": result,
        },
        sort_keys=True,
    )
    + "\n",
    encoding="utf-8",
)
print(f"Score: {reward:.6f}")
PY

cp /workspace/workflow.ows /logs/artifacts/workflow.ows 2>/dev/null || true
cp /workspace/ranked.csv /logs/artifacts/ranked.csv 2>/dev/null || true
cp /workspace/predictions.csv /logs/artifacts/predictions.csv 2>/dev/null || true
cp /workspace/scatter.png /logs/artifacts/scatter.png 2>/dev/null || true
if [ -d /workspace/screenshots ]; then
  mkdir -p /logs/artifacts/screenshots
  cp -a /workspace/screenshots/. /logs/artifacts/screenshots/ 2>/dev/null || true
fi
exit 0
