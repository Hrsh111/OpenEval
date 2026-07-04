"""Deterministic verifier for occlusion-depth-ordering.

The solver outputs, for each panel, the front-to-back depth order of the labelled
blobs in /app/output/answer.json, e.g.:

    {"panel_01": ["B","D","A","C"], "panel_02": ["A","C","E","B","D"], ...}

Scoring is pure structural exact-logic on the OVERLAPPING pairs only (a pair's
relative depth is only determinable when the blobs actually overlap). For every
overlapping pair (X,Y) the hidden ground-truth fixes which is in front; the
candidate's order is correct on that pair iff it agrees. The score is the global
pairwise accuracy renormalised so that a RANDOM ordering scores ~0 and the
correct ordering scores 1.0:

    score = clamp( (correct_pairs / total_pairs - 0.5) / 0.5 , 0, 1 )

No rendering, no perceptual metric, no LLM judge -- a single rock-solid number.
"""
import json
from pathlib import Path

OUTPUT_DIR = Path("/app/output")
REFERENCE = Path("/tests/reference/ground_truth.json")
ANSWER = OUTPUT_DIR / "answer.json"


def _rank(order):
    """letter -> depth index (0 = front)."""
    return {str(l).strip().upper(): i for i, l in enumerate(order)}


def score() -> float:
    gt = json.loads(REFERENCE.read_text())
    diag = {"panels": {}, "total_pairs": 0, "correct_pairs": 0}

    if not ANSWER.exists():
        print("missing /app/output/answer.json")
        print("Final score: 0.0000")
        return 0.0
    try:
        ans = json.loads(ANSWER.read_text())
    except Exception as exc:  # noqa: BLE001
        print(f"invalid answer.json: {exc}")
        print("Final score: 0.0000")
        return 0.0
    if not isinstance(ans, dict):
        print("answer.json must be an object {panel: [letters...]}")
        print("Final score: 0.0000")
        return 0.0

    total = 0
    correct = 0
    for panel, info in gt.items():
        pairs = info["overlapping_pairs"]
        true_rank = _rank(info["front_to_back"])
        letters = set(true_rank)
        pred = ans.get(panel)
        pred_rank = _rank(pred) if isinstance(pred, list) else {}
        # a panel answer is only valid if it is a permutation of the panel's letters
        valid = isinstance(pred, list) and set(_rank(pred)) == letters and len(pred) == len(letters)
        pc = 0
        for x, y in pairs:
            total += 1
            if not valid:
                continue
            xu, yu = x.upper(), y.upper()
            true_front = xu if true_rank[xu] < true_rank[yu] else yu
            pred_front = xu if pred_rank[xu] < pred_rank[yu] else yu
            if true_front == pred_front:
                correct += 1
                pc += 1
        diag["panels"][panel] = {"pairs": len(pairs), "correct": pc, "valid": valid}

    acc = (correct / total) if total else 0.0
    final = max(0.0, min(1.0, (acc - 0.5) / 0.5))
    diag.update({"total_pairs": total, "correct_pairs": correct,
                 "pairwise_accuracy": round(acc, 4), "final": round(final, 4)})
    print(json.dumps(diag, indent=2))
    print(f"Final score: {final:.4f}")
    return final


if __name__ == "__main__":
    score()
