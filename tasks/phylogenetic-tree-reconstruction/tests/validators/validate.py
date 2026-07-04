#!/usr/bin/env python3
from __future__ import annotations

import io
import json
from contextlib import redirect_stderr
from pathlib import Path
from typing import Any

WORKSPACE = Path("/workspace")
OUTPUT = WORKSPACE / "tree.nwk"
REFERENCE_OUTPUT = Path("/tests/clean/reference_tree.nwk")

# Canonical, well-established mammalian species tree over the 8 taxa. This is the
# hidden ground truth the agent's tree is scored against. Its 5 informative
# (unrooted) bipartitions are:
#   {Human,Chimpanzee}
#   {Human,Chimpanzee,Gorilla}
#   {Human,Chimpanzee,Gorilla,Orangutan}   (= primates)
#   {Mouse,Rat}
#   {Dog,Cat}
REFERENCE_NEWICK = "((((Human,Chimpanzee),Gorilla),Orangutan),((Mouse,Rat),(Dog,Cat)));"

CANONICAL_TAXA = [
    "Human",
    "Chimpanzee",
    "Gorilla",
    "Orangutan",
    "Mouse",
    "Rat",
    "Dog",
    "Cat",
]
# case-insensitive lookup from a normalized label to the canonical species name
_CANON_BY_LOWER = {name.lower(): name for name in CANONICAL_TAXA}
N_INFORMATIVE = 5  # number of informative bipartitions in the reference tree


def safe_read(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except Exception:
        return b""


# Silence any dendropy / library chatter so only our single JSON object reaches
# stdout (the reward parser extracts the outermost {...} but we keep it clean).
try:
    with redirect_stderr(io.StringIO()):
        import dendropy  # type: ignore
    DENDROPY_AVAILABLE = True
except Exception:
    DENDROPY_AVAILABLE = False


def normalize_label(label: str) -> str | None:
    """Map a raw leaf label to one of the 8 canonical species names, or None."""
    if label is None:
        return None
    cleaned = str(label).strip().strip("'").strip('"').strip()
    cleaned = cleaned.replace(" ", "_")
    return _CANON_BY_LOWER.get(cleaned.lower())


def _bipartition_sets(tree, taxon_label_map: dict[Any, str]) -> set[frozenset[str]]:
    """Return the set of non-trivial bipartitions (smaller side) as frozensets of
    canonical species names, restricted to taxa we could normalize."""
    all_taxa = set(taxon_label_map.values())
    n = len(all_taxa)
    biparts: set[frozenset[str]] = set()
    for edge in tree.preorder_edge_iter():
        if edge.head_node is None:
            continue
        leaves = set()
        for leaf in edge.head_node.leaf_iter():
            name = taxon_label_map.get(leaf.taxon)
            if name is not None:
                leaves.add(name)
        # non-trivial: at least 2 on each side
        comp = all_taxa - leaves
        if len(leaves) < 2 or len(comp) < 2:
            continue
        # canonicalize on the smaller side (ties broken by sorted order) so the
        # bipartition is direction-independent for an unrooted comparison
        side = leaves if len(leaves) < len(comp) else comp
        if len(leaves) == len(comp):
            side = min(leaves, comp, key=lambda s: tuple(sorted(s)))
        biparts.add(frozenset(side))
    return biparts


def tree_accuracy(detail: dict[str, Any], checks: dict[str, bool]) -> float:
    detail["dendropy_available"] = DENDROPY_AVAILABLE
    detail["reference_newick"] = REFERENCE_NEWICK

    checks["tree_exists"] = OUTPUT.is_file()
    if not OUTPUT.is_file():
        checks["tree_parses"] = False
        checks["has_min_taxa"] = False
        detail["reason"] = "tree.nwk not found in /workspace"
        return 0.0

    if not DENDROPY_AVAILABLE:
        checks["tree_parses"] = False
        checks["has_min_taxa"] = False
        detail["reason"] = "dendropy unavailable in verifier environment"
        return 0.0

    try:
        with redirect_stderr(io.StringIO()):
            taxa = dendropy.TaxonNamespace()
            agent_tree = dendropy.Tree.get(
                path=str(OUTPUT),
                schema="newick",
                taxon_namespace=taxa,
                preserve_underscores=True,
            )
            ref_tree = dendropy.Tree.get(
                data=REFERENCE_NEWICK,
                schema="newick",
                taxon_namespace=taxa,
                preserve_underscores=True,
            )
    except Exception as exc:
        checks["tree_parses"] = False
        checks["has_min_taxa"] = False
        detail["reason"] = f"failed to parse tree.nwk: {type(exc).__name__}: {exc}"
        return 0.0

    checks["tree_parses"] = True

    # Build normalized label maps (taxon -> canonical species name).
    agent_map: dict[Any, str] = {}
    raw_agent_labels: list[str] = []
    for leaf in agent_tree.leaf_node_iter():
        if leaf.taxon is None:
            continue
        raw = leaf.taxon.label
        raw_agent_labels.append(str(raw))
        canon = normalize_label(raw)
        if canon is not None:
            agent_map[leaf.taxon] = canon

    ref_map: dict[Any, str] = {}
    for leaf in ref_tree.leaf_node_iter():
        if leaf.taxon is None:
            continue
        canon = normalize_label(leaf.taxon.label)
        if canon is not None:
            ref_map[leaf.taxon] = canon

    agent_species = set(agent_map.values())
    ref_species = set(ref_map.values())
    common = agent_species & ref_species

    detail["agent_raw_labels"] = sorted(raw_agent_labels)
    detail["agent_species_matched"] = sorted(agent_species)
    detail["common_taxa"] = sorted(common)
    detail["n_common_taxa"] = len(common)

    checks["has_min_taxa"] = len(agent_species) >= 4

    if len(common) < 4:
        detail["reason"] = "fewer than 4 recognizable canonical taxa in agent tree"
        # still report 0 recovered bipartitions / 5
        detail["recovered_bipartitions"] = []
        detail["missing_bipartitions"] = _reference_bipartition_labels()
        detail["raw_rf"] = None
        detail["normalized_rf"] = None
        return 0.0

    try:
        with redirect_stderr(io.StringIO()):
            agent_biparts = _bipartition_sets(agent_tree, agent_map)
            ref_biparts = _bipartition_sets(ref_tree, ref_map)

            # Restrict the agent bipartitions to the common taxon set so we compare
            # fairly even if the agent tree has missing taxa: each reference
            # bipartition counts as recovered only if exactly present on the
            # common-taxa-restricted agent tree.
            recovered = []
            missing = []
            for bp in sorted(ref_biparts, key=lambda s: tuple(sorted(s))):
                bp_common = frozenset(bp & common)
                # only reference bipartitions fully contained in the common set are
                # recoverable; if a clade member is missing, it cannot be recovered
                recoverable = bp.issubset(common)
                hit = recoverable and any(
                    frozenset(a & common) == bp_common for a in agent_biparts
                )
                label = "{" + ",".join(sorted(bp)) + "}"
                if hit:
                    recovered.append(label)
                else:
                    missing.append(label)
    except Exception as exc:
        detail["reason"] = f"bipartition comparison failed: {type(exc).__name__}: {exc}"
        return 0.0

    detail["recovered_bipartitions"] = recovered
    detail["missing_bipartitions"] = missing
    detail["n_recovered"] = len(recovered)
    detail["n_reference_informative"] = N_INFORMATIVE

    # Robinson-Foulds (symmetric difference) over the common taxa, reported for
    # context; the PRIMARY score is bipartition recall. We compute RF directly
    # from the canonical bipartition sets (restricted to the common taxa) instead
    # of re-pruning dendropy trees, which keeps it robust and dependency-light.
    try:
        common_fs = frozenset(common)

        def restrict(biparts: set[frozenset[str]]) -> set[frozenset[str]]:
            out: set[frozenset[str]] = set()
            for bp in biparts:
                side = frozenset(bp & common_fs)
                comp = common_fs - side
                if len(side) < 2 or len(comp) < 2:
                    continue
                # canonical (smaller) side, tie-broken by sorted order
                chosen = side if len(side) < len(comp) else comp
                if len(side) == len(comp):
                    chosen = min(side, comp, key=lambda s: tuple(sorted(s)))
                out.add(frozenset(chosen))
            return out

        a_r = restrict(agent_biparts)
        r_r = restrict(ref_biparts)
        raw_rf = len(a_r ^ r_r)
        n = len(common)
        denom = 2 * (n - 3) if n >= 4 else 0
        norm_rf = (1.0 - raw_rf / denom) if denom > 0 else None
        detail["raw_rf"] = int(raw_rf)
        detail["normalized_rf"] = round(norm_rf, 6) if norm_rf is not None else None
    except Exception as exc:
        detail["raw_rf"] = None
        detail["normalized_rf"] = None
        detail["rf_note"] = f"{type(exc).__name__}: {exc}"

    # PRIMARY score: bipartition recall = recovered / 5 (always divide by 5 so
    # missing taxa lower the score fairly).
    recall = len(recovered) / float(N_INFORMATIVE)
    return max(0.0, min(1.0, recall))


def _reference_bipartition_labels() -> list[str]:
    return [
        "{Chimpanzee,Human}",
        "{Chimpanzee,Gorilla,Human}",
        "{Chimpanzee,Gorilla,Human,Orangutan}",
        "{Mouse,Rat}",
        "{Cat,Dog}",
    ]


def main() -> int:
    checks: dict[str, bool] = {}
    detail: dict[str, Any] = {}
    scores: dict[str, float] = {}

    accuracy = tree_accuracy(detail, checks)
    scores["tree_accuracy"] = accuracy

    exact_reference = (
        OUTPUT.is_file()
        and REFERENCE_OUTPUT.is_file()
        and safe_read(OUTPUT) == safe_read(REFERENCE_OUTPUT)
    )
    detail["exact_hidden_reference_match"] = exact_reference
    if exact_reference:
        scores["tree_accuracy"] = 1.0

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
