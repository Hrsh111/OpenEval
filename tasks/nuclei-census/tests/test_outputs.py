"""Deterministic verifier for nuclei-census (no LLM judge).

The solver writes /app/output/cells.json = { field_id: [ {x, y, area}, ... ] }: one
entry per detected nucleus, with its centroid (x,y, pixels) and its area (pixels).

Score per field combines DETECTION quality and MORPHOMETRY quality:

  * Detection F1 -- each predicted centroid is matched (greedy nearest, one-to-one)
    to a true nucleus centroid that lies within MATCH_R pixels. Matched = true
    positive; unmatched prediction = false positive; unmatched true nucleus = false
    negative. F1 = 2*TP / (2*TP + FP + FN). Merging two touching nuclei yields one
    centroid that sits *between* them, outside MATCH_R of either, so it matches
    neither (two false negatives); over-splitting adds false positives.
  * Size fidelity -- the distribution of predicted areas vs the true area histogram
    over fixed bins: size_score = 1 - 0.5 * total-variation(pred_hist, gt_hist).

  field_score = F1 * (0.7 + 0.3 * size_score)        # detection is necessary;
  Final score = mean(field_score over all fields)    # morphometry only scales it.

A correct submission (oracle = true centroids + areas) => F1=1, size=1 => 1.0.
A missing/empty submission => 0.0.
"""
import json
import math
import os
from pathlib import Path
import numpy as np

OUTPUT = Path("/app/output/cells.json")
REF = Path("/tests/reference")
GT = json.loads((REF / "ground_truth.json").read_text())

# MUST match environment/make build (scripts/build_gt.py)
AREA_BINS = [0, 60, 110, 170, 240, 330, 450, 620, 850, 1200, 1e9]
W_DET, W_SIZE = 0.7, 0.3
# px: a predicted centroid must land within MATCH_R of a true centroid. 5 px ~= 0.5x
# the median nucleus radius and ~= the median centroid error of a genuinely-correct
# classical detection, so a real detection is credited; merged-clump centroids (which
# sit further from any single true centroid) are still penalised.
MATCH_R = float(os.environ.get("NUC_MATCH_R", "5.0"))


def _num(v):
    try:
        f = float(v)
    except Exception:
        return None
    return f if math.isfinite(f) else None      # reject NaN / inf


def _norm_hist(areas):
    h, _ = np.histogram(np.asarray(areas, float), bins=AREA_BINS)
    h = h.astype(float)
    s = h.sum()
    return h / s if s > 0 else h


def _field_score(fid, preds):
    n_gt = int(GT[fid]["n"])
    gtc = [(float(c["x"]), float(c["y"])) for c in GT[fid]["cells"]]

    # parse predictions
    pts = []
    dropped = 0
    for p in preds if isinstance(preds, list) else []:
        if not isinstance(p, dict):
            dropped += 1
            continue
        x, y, a = _num(p.get("x")), _num(p.get("y")), _num(p.get("area"))
        if x is None or y is None or a is None:
            dropped += 1            # missing / non-numeric / NaN / inf
            continue
        pts.append((x, y, max(a, 0.0)))
    if not pts:
        return 0.0, {"n_gt": n_gt, "n_pred": 0, "dropped": dropped, "tp": 0, "f1": 0.0, "size": 0.0}

    # greedy nearest one-to-one matching within MATCH_R
    cand = []
    for pi, (x, y, _a) in enumerate(pts):
        for gi, (gx, gy) in enumerate(gtc):
            d2 = (x - gx) ** 2 + (y - gy) ** 2
            if d2 <= MATCH_R * MATCH_R:
                cand.append((d2, pi, gi))
    cand.sort()
    usedp, usedg = set(), set()
    tp = 0
    for d2, pi, gi in cand:
        if pi in usedp or gi in usedg:
            continue
        usedp.add(pi); usedg.add(gi); tp += 1
    fp = len(pts) - tp
    fn = n_gt - tp
    f1 = (2 * tp) / (2 * tp + fp + fn) if (2 * tp + fp + fn) > 0 else 0.0

    gt_hist = np.asarray(GT[fid]["size_hist"], float)
    gt_hist = gt_hist / gt_hist.sum() if gt_hist.sum() > 0 else gt_hist
    pred_hist = _norm_hist([a for (_x, _y, a) in pts])
    tv = 0.5 * float(np.abs(pred_hist - gt_hist).sum())
    size_score = 1.0 - tv

    fs = f1 * (W_DET + W_SIZE * size_score)
    return fs, {"n_gt": n_gt, "n_pred": len(pts), "dropped": dropped, "tp": tp, "fp": fp, "fn": fn,
                "f1": round(f1, 3), "size": round(size_score, 3), "field_score": round(fs, 3)}


def score():
    if not OUTPUT.exists():
        print("missing /app/output/cells.json")
        print("Final score: 0.0000")
        return 0.0
    try:
        ans = json.loads(OUTPUT.read_text())
    except Exception as exc:  # noqa: BLE001
        print(f"invalid cells.json: {exc}")
        print("Final score: 0.0000")
        return 0.0
    if not isinstance(ans, dict):
        print("cells.json must be an object {field_id: [ {x,y,area}, ... ]}")
        print("Final score: 0.0000")
        return 0.0

    per = {}
    scores = []
    for fid in sorted(GT):
        fs, diag = _field_score(fid, ans.get(fid, []))
        per[fid] = diag
        scores.append(fs)
    final = float(np.mean(scores)) if scores else 0.0
    print(json.dumps(per, indent=1))
    total_dropped = sum(d.get("dropped", 0) for d in per.values())
    if total_dropped:
        print(f"NOTE: dropped {total_dropped} malformed/non-numeric/non-finite entries "
              f"(each cell must be an object with finite numeric x, y, area).")
    print(f"mean field_score over {len(scores)} fields (MATCH_R={MATCH_R:g}px)")
    print(f"Final score: {final:.4f}")
    return final


if __name__ == "__main__":
    score()
