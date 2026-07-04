#!/usr/bin/env bash
set +e

mkdir -p /logs/verifier /logs/artifacts
python3 /tests/validators/validate.py > /logs/verifier/validator.log 2>&1
status=$?
cat /logs/verifier/validator.log

python3 - "$status" <<'PY'
import json
import sys
from pathlib import Path

status = int(sys.argv[1])
validator_log = Path("/logs/verifier/validator.log")
reward_txt = Path("/logs/verifier/reward.txt")
reward_json = Path("/logs/verifier/reward.json")
reward_detail_json = Path("/logs/verifier/reward_detail.json")

try:
    _raw = validator_log.read_text(encoding="utf-8")
    # The validator must print one JSON object, but library noise (e.g. RDKit
    # warnings) can prepend lines; extract the outermost {...} block.
    _s, _e = _raw.find("{"), _raw.rfind("}")
    result = json.loads(_raw[_s : _e + 1] if _s >= 0 and _e > _s else _raw)
except Exception as exc:
    result = {"checks": {}, "scores": {}, "detail": {}, "parse_error": type(exc).__name__}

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
    score_component("structure_identity", scores.get("structure_identity"), 100),
]

total_weight = sum(item["weight"] for item in components)
earned_weight = sum(item["earned"] for item in components)
deliverable_gate = bool(checks.get("output_exists") and checks.get("output_parses"))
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
                "mode": "structure_identity_only",
                "formula": "structure_identity",
                "zero_reward_gate": "requires readable molecule.mol that parses",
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

cp /workspace/molecule.mol /logs/artifacts/molecule.mol 2>/dev/null || true
if [ -d /workspace/screenshots ]; then
  mkdir -p /logs/artifacts/screenshots
  cp -a /workspace/screenshots/. /logs/artifacts/screenshots/ 2>/dev/null || true
fi
exit 0
