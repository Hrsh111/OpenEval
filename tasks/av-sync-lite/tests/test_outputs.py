"""Deterministic verifier for av-sync-lite."""

from __future__ import annotations

import json
from pathlib import Path


OUTPUT_PATH = Path('/app/output/sync_events.json')
REFERENCE_PATH = Path("/app/reference/expected_output.json")
DELIVERABLE_TYPE = 'json'


def _load_output():
    if not OUTPUT_PATH.exists():
        raise AssertionError(f"missing deliverable: {OUTPUT_PATH}")
    if DELIVERABLE_TYPE == "json":
        try:
            return json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise AssertionError(f"invalid JSON in {OUTPUT_PATH}: {exc}") from exc
    return OUTPUT_PATH.read_text(encoding="utf-8").strip()


def _load_reference():
    if not REFERENCE_PATH.exists():
        raise AssertionError(f"missing reference file: {REFERENCE_PATH}")
    if DELIVERABLE_TYPE == "json":
        return json.loads(REFERENCE_PATH.read_text(encoding="utf-8"))
    return REFERENCE_PATH.read_text(encoding="utf-8").strip()


def score() -> float:
    """Return a deterministic score in [0, 1]."""

    candidate = _load_output()
    expected = _load_reference()
    return 1.0 if candidate == expected else 0.0


def test_deliverable_exists() -> None:
    assert OUTPUT_PATH.exists(), f"missing deliverable: {OUTPUT_PATH}"


def test_output_matches_reference() -> None:
    assert score() == 1.0


if __name__ == "__main__":
    final = score()
    print(json.dumps({"score": final, "deliverable": str(OUTPUT_PATH)}, indent=2))
    print(f"Final score: {final:.4f}")

