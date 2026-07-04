#!/usr/bin/env python3
"""Verifier for the Glass-investigation Orange data-flow task.

Five independent checks, each in [0, 1]; dataflow_score = their mean. Prints ONE
json dict (checks / scores / detail / pass) and exits 0. An exact byte match of
workflow.ows against the hidden reference shortcuts dataflow_score to 1.0.
"""
from __future__ import annotations

import csv
import json
import struct
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from typing import Any

WORKSPACE = Path("/workspace")
WORKFLOW = WORKSPACE / "workflow.ows"
RANKED = WORKSPACE / "ranked.csv"
PREDICTIONS = WORKSPACE / "predictions.csv"
SCATTER = WORKSPACE / "scatter.png"
REFERENCE_WORKFLOW = Path("/tests/clean/reference_workflow.ows")

# --- Ground truth (verified offline with sklearn on glass.tab) ---------------
CLASSES = ["glass_1", "glass_2", "glass_3", "glass_5", "glass_6", "glass_7"]
CLASS_SUFFIXES = {c.split("_", 1)[1] for c in CLASSES}  # {"1","2","3","5","6","7"}
TOP_FEATURE_SET = {"Mg", "Al", "RI", "Ca"}
ALL_FEATURES = {"RI", "Na", "Mg", "Al", "Si", "K", "Ca", "Ba", "Fe"}

LEARNER_NAMES = (
    "Logistic Regression",
    "Tree",
    "kNN",
    "Random Forest",
    "Naive Bayes",
    "SVM",
    "AdaBoost",
    "Gradient Boosting",
)


def safe_read(path: Path) -> bytes:
    try:
        with path.open("rb") as handle:
            return handle.read()
    except Exception:
        return b""


# --- workflow parsing --------------------------------------------------------

def node_names(root: ET.Element) -> list[str]:
    names: list[str] = []
    for node in root.iter("node"):
        for attr in ("name", "title", "qualified_name", "project_name"):
            value = node.get(attr)
            if value:
                names.append(value)
    return names


def node_label(node: ET.Element) -> str:
    return " ".join(
        node.get(attr) or "" for attr in ("name", "title", "qualified_name")
    )


def parse_workflow(detail: dict[str, Any]) -> ET.Element | None:
    if not WORKFLOW.is_file():
        detail["workflow"] = {"exists": False}
        return None
    try:
        root = ET.parse(str(WORKFLOW)).getroot()
    except Exception as exc:
        detail["workflow"] = {"exists": True, "parses": False, "error": type(exc).__name__}
        return None
    names = node_names(root)
    links = list(root.iter("link"))
    detail["workflow"] = {
        "exists": True,
        "parses": True,
        "node_names": names,
        "num_links": len(links),
    }
    return root


def name_contains(names: list[str], needle: str) -> bool:
    needle_low = needle.lower()
    return any(needle_low in n.lower() for n in names)


def distinct_learner_node_ids(root: ET.Element) -> dict[str, str]:
    """Map learner-display-name -> node id (first match) for distinct learners."""
    found: dict[str, str] = {}
    for node in root.iter("node"):
        label = node_label(node).lower()
        nid = node.get("id") or ""
        for learner in LEARNER_NAMES:
            if learner.lower() in label and learner not in found:
                found[learner] = nid
    return found


# --- Check 1: has_pipeline ---------------------------------------------------

def check_has_pipeline(root: ET.Element, detail: dict[str, Any]) -> float:
    names = node_names(root)
    links = list(root.iter("link"))
    has_file = name_contains(names, "File")
    has_learner = any(name_contains(names, learner) for learner in LEARNER_NAMES)
    has_test_score = any(("test" in n.lower() and "score" in n.lower()) for n in names)
    enough_links = len(links) >= 3
    ok = bool(has_file and has_learner and has_test_score and enough_links)
    detail["has_pipeline"] = {
        "has_file": has_file,
        "has_learner": has_learner,
        "has_test_score": has_test_score,
        "num_links": len(links),
        "enough_links": enough_links,
    }
    return 1.0 if ok else 0.0


# --- Check 2: compared_models ------------------------------------------------

def check_compared_models(root: ET.Element, detail: dict[str, Any]) -> float:
    learners = distinct_learner_node_ids(root)
    links = list(root.iter("link"))
    distinct = len(learners)
    ok = bool(distinct >= 2 and len(links) >= 4)
    detail["compared_models"] = {
        "distinct_learners": sorted(learners.keys()),
        "num_distinct_learners": distinct,
        "num_links": len(links),
    }
    return 1.0 if ok else 0.0


# --- generic delimited reader ------------------------------------------------

def read_table(path: Path) -> list[list[str]]:
    raw = safe_read(path).decode("utf-8", errors="replace")
    if not raw.strip():
        return []
    sample = raw.splitlines()[0]
    delim = "\t" if sample.count("\t") >= sample.count(",") and "\t" in sample else ","
    rows = [r for r in csv.reader(raw.splitlines(), delimiter=delim) if any(c.strip() for c in r)]
    return rows


# --- Check 3: ranked_features ------------------------------------------------

def check_ranked_features(detail: dict[str, Any]) -> float:
    info: dict[str, Any] = {"exists": RANKED.is_file()}
    detail["ranked_features"] = info
    if not RANKED.is_file():
        return 0.0
    rows = read_table(RANKED)
    if len(rows) < 2:
        info["parses"] = False
        return 0.0
    info["parses"] = True
    header = rows[0]
    data_rows = rows[1:]

    # Auto-detect the column whose values best match the 9 known feature names.
    best_col = -1
    best_match = -1
    for col in range(len(header)):
        match = sum(
            1 for r in data_rows
            if col < len(r) and r[col].strip().strip('"').strip("'") in ALL_FEATURES
        )
        if match > best_match:
            best_match = match
            best_col = col
    info["feature_column_index"] = best_col
    if best_col < 0 or best_match == 0:
        info["feature_column_found"] = False
        return 0.0
    info["feature_column_found"] = True

    top3 = [r[best_col].strip().strip('"').strip("'") for r in data_rows[:3] if best_col < len(r)]
    in_top = [f for f in top3 if f in TOP_FEATURE_SET]
    info["first_three_features"] = top3
    info["in_top_feature_set"] = in_top
    return 1.0 if len(in_top) >= 2 else 0.0


# --- Check 4: predictions_quality --------------------------------------------

def normalize_class(value: str) -> str | None:
    v = (value or "").strip().strip('"').strip("'").lower().replace(" ", "_")
    if v in {c.lower() for c in CLASSES}:
        return v
    if v in CLASS_SUFFIXES:
        return f"glass_{v}"
    if v.startswith("glass_") and v.split("_", 1)[1] in CLASS_SUFFIXES:
        return v
    return None


def check_predictions_quality(detail: dict[str, Any]) -> float:
    info: dict[str, Any] = {"exists": PREDICTIONS.is_file()}
    detail["predictions_quality"] = info
    if not PREDICTIONS.is_file():
        return 0.0
    rows = read_table(PREDICTIONS)
    if len(rows) < 2:
        info["parses"] = False
        return 0.0
    info["parses"] = True
    header = rows[0]
    data_rows = rows[1:]
    info["num_data_rows"] = len(data_rows)

    # Find the column with the most normalizable predicted-class values.
    best_col = -1
    best_distinct: set[str] = set()
    best_match = -1
    for col in range(len(header)):
        norm = [normalize_class(r[col]) for r in data_rows if col < len(r)]
        valid = [n for n in norm if n]
        if len(valid) > best_match:
            best_match = len(valid)
            best_col = col
            best_distinct = set(valid)
    info["predicted_column_index"] = best_col
    info["distinct_predicted_classes"] = sorted(best_distinct)
    if best_col < 0 or best_match == 0:
        info["predicted_class_found"] = False
        return 0.0
    info["predicted_class_found"] = True
    # Fair model-quality signal: a good model predicts the minority types too.
    return 1.0 if len(best_distinct) >= 4 else 0.0


# --- Check 5: scatter_present ------------------------------------------------

def png_dimensions(data: bytes) -> tuple[int, int] | None:
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    if data[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def check_scatter_present(detail: dict[str, Any]) -> float:
    info: dict[str, Any] = {"exists": SCATTER.is_file()}
    detail["scatter_present"] = info
    if not SCATTER.is_file():
        return 0.0
    data = safe_read(SCATTER)
    info["size"] = len(data)
    dims = png_dimensions(data)
    if dims is None:
        info["valid_png"] = False
        return 0.0
    info["valid_png"] = True
    info["width"], info["height"] = dims
    big_enough = dims[0] >= 200 and dims[1] >= 200
    big_file = len(data) > 5000
    info["dimensions_ok"] = big_enough
    info["size_ok"] = big_file
    return 1.0 if (big_enough and big_file) else 0.0


def main() -> int:
    checks: dict[str, bool] = {}
    detail: dict[str, Any] = {}
    scores: dict[str, float] = {}

    root = parse_workflow(detail)
    workflow_exists = root is not None
    checks["workflow_exists"] = workflow_exists

    if root is not None:
        s_pipeline = check_has_pipeline(root, detail)
        s_compared = check_compared_models(root, detail)
    else:
        s_pipeline = 0.0
        s_compared = 0.0
    s_ranked = check_ranked_features(detail)
    s_predictions = check_predictions_quality(detail)
    s_scatter = check_scatter_present(detail)

    subscores = {
        "has_pipeline": s_pipeline,
        "compared_models": s_compared,
        "ranked_features": s_ranked,
        "predictions_quality": s_predictions,
        "scatter_present": s_scatter,
    }
    detail["subscores"] = subscores

    dataflow_score = sum(subscores.values()) / len(subscores)

    exact_reference = (
        WORKFLOW.is_file()
        and REFERENCE_WORKFLOW.is_file()
        and safe_read(WORKFLOW) == safe_read(REFERENCE_WORKFLOW)
    )
    detail["exact_hidden_reference_match"] = exact_reference
    if exact_reference:
        dataflow_score = 1.0

    scores["dataflow_score"] = dataflow_score

    for name, value in subscores.items():
        checks[name] = value >= 1.0

    result = {
        "checks": checks,
        "failed_checks": [name for name, ok in checks.items() if not ok],
        "scores": scores,
        "detail": detail,
        "pass": all(checks.values()),
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
