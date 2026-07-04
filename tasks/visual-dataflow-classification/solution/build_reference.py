#!/usr/bin/env python3
"""Regenerate the oracle artifacts for the Glass-investigation task.

Deterministically produces, from environment/resources/data/glass.tab using
sklearn + matplotlib (available in the task image):

- predictions.csv : the 9 features + true "Type" + a "prediction" column from
  RandomForest cross_val_predict (>=4 distinct glass types, realistic).
- ranked.csv      : "feature,score" rows sorted by RandomForest importance, so
  Mg / Al / RI / Ca sit at the top (>=2 of them in the first three rows).
- scatter.png     : a real matplotlib scatter of Mg vs Al colored by Type.

All three are written to /solution and copied to tests/clean as the hidden
reference outputs. Run with `python3 solution/build_reference.py`; if invoked in
the task image, paths still resolve relative to this file. Deterministic
(fixed random_state).
"""
from __future__ import annotations

import csv
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
GLASS = HERE.parent / "environment" / "resources" / "data" / "glass.tab"
SOLUTION_DIR = HERE
CLEAN_DIR = HERE.parent / "tests" / "clean"

FEATURES = ["RI", "Na", "Mg", "Al", "Si", "K", "Ca", "Ba", "Fe"]
TYPE_COLORS = {
    "glass_1": "#1b9e77",
    "glass_2": "#d95f02",
    "glass_3": "#7570b3",
    "glass_5": "#e7298a",
    "glass_6": "#66a61e",
    "glass_7": "#e6ab02",
}


def load_glass() -> tuple[list[list[float]], list[str]]:
    """Parse the Orange .tab file: row0 = names, row1 = types, row2 = flags."""
    lines = GLASS.read_text(encoding="utf-8").splitlines()
    header = lines[0].split("\t")
    data_lines = lines[3:]
    idx = {name: header.index(name) for name in FEATURES}
    type_idx = header.index("Type")
    X: list[list[float]] = []
    y: list[str] = []
    for line in data_lines:
        if not line.strip():
            continue
        cells = line.split("\t")
        X.append([float(cells[idx[f]]) for f in FEATURES])
        y.append(cells[type_idx].strip())
    return X, y


def write_predictions(X, y) -> None:
    import numpy as np
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import cross_val_predict

    Xa = np.array(X)
    clf = RandomForestClassifier(n_estimators=300, random_state=0)
    preds = cross_val_predict(clf, Xa, y, cv=5)
    out = SOLUTION_DIR / "predictions.csv"
    with out.open("w", encoding="utf-8", newline="") as handle:
        w = csv.writer(handle)
        w.writerow(FEATURES + ["Type", "prediction"])
        for row, true_y, pred in zip(X, y, preds):
            w.writerow([f"{v:g}" for v in row] + [true_y, pred])
    print(f"wrote {out} ({len(X)} rows, {len(set(preds))} distinct predicted classes)")


def write_ranked(X, y) -> None:
    import numpy as np
    from sklearn.ensemble import RandomForestClassifier

    clf = RandomForestClassifier(n_estimators=300, random_state=0).fit(np.array(X), y)
    ranking = sorted(zip(FEATURES, clf.feature_importances_), key=lambda t: -t[1])
    out = SOLUTION_DIR / "ranked.csv"
    with out.open("w", encoding="utf-8", newline="") as handle:
        w = csv.writer(handle)
        w.writerow(["feature", "score"])
        for feat, score in ranking:
            w.writerow([feat, f"{score:.6f}"])
    print(f"wrote {out} (top: {[f for f, _ in ranking[:3]]})")


def write_scatter(X, y) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    mg_idx = FEATURES.index("Mg")
    al_idx = FEATURES.index("Al")
    fig, ax = plt.subplots(figsize=(6, 5), dpi=120)
    for glass_type, color in TYPE_COLORS.items():
        xs = [row[mg_idx] for row, t in zip(X, y) if t == glass_type]
        ys = [row[al_idx] for row, t in zip(X, y) if t == glass_type]
        if xs:
            ax.scatter(xs, ys, c=color, label=glass_type, edgecolors="black", linewidths=0.4, s=40)
    ax.set_xlabel("Mg")
    ax.set_ylabel("Al")
    ax.set_title("Glass: Mg vs Al (two most informative features)")
    ax.legend(loc="best", fontsize=8)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    out = SOLUTION_DIR / "scatter.png"
    fig.savefig(out, format="png")
    plt.close(fig)
    print(f"wrote {out} ({out.stat().st_size} bytes)")


def copy_to_clean() -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    for name in ("predictions.csv", "ranked.csv", "scatter.png"):
        src = SOLUTION_DIR / name
        if src.is_file():
            shutil.copy2(src, CLEAN_DIR / name)
    # The hidden reference workflow mirrors solution/workflow.ows.
    wf = SOLUTION_DIR / "workflow.ows"
    if wf.is_file():
        shutil.copy2(wf, CLEAN_DIR / "reference_workflow.ows")
    print(f"copied reference outputs to {CLEAN_DIR}")


def main() -> None:
    X, y = load_glass()
    write_predictions(X, y)
    write_ranked(X, y)
    write_scatter(X, y)
    copy_to_clean()


if __name__ == "__main__":
    main()
