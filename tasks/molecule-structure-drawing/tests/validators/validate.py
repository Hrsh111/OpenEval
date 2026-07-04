#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

WORKSPACE = Path("/workspace")
OUTPUT = WORKSPACE / "molecule.mol"
REFERENCE_OUTPUT = Path("/tests/clean/reference_molecule.mol")

# Hidden ground truth for strychnine (PubChem CID 441071). Only the InChIKey +
# SMILES are pinned; every structural sub-score count is DERIVED from the
# reference molecule at runtime, so this verifier works for any target molecule.
REFERENCE_INCHIKEY = "QMGVPVSNSZLJIA-FVWCLLPLSA-N"
REFERENCE_SMILES = "C1CN2CC3=CCO[C@H]4CC(=O)N5[C@H]6[C@H]4[C@H]3C[C@H]2[C@@]61C7=CC=CC=C75"


def safe_read(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except Exception:
        return b""


def inchikey_first_block(key: str) -> str:
    return key.split("-", 1)[0] if key else ""


# ---------------------------------------------------------------------------
# RDKit-backed analysis (preferred).
# ---------------------------------------------------------------------------
try:
    from rdkit import Chem  # type: ignore
    from rdkit.Chem import AllChem, DataStructs, rdMolDescriptors  # type: ignore
    from rdkit import RDLogger  # type: ignore

    # RDKit emits C++ parse warnings + deprecation notices that otherwise land in
    # the validator's stdout and corrupt the single-JSON-object contract the
    # reward parser relies on. Silence them so only our JSON is printed.
    RDLogger.DisableLog("rdApp.*")
    RDKIT_AVAILABLE = True
except Exception:
    RDKIT_AVAILABLE = False


def rdkit_mol_from_molfile(path: Path):
    try:
        mol = Chem.MolFromMolFile(str(path), sanitize=True)
        return mol
    except Exception:
        return None


def rdkit_mol_from_smiles(smiles: str):
    try:
        return Chem.MolFromSmiles(smiles)
    except Exception:
        return None


def rdkit_inchikey(mol) -> str:
    try:
        return Chem.MolToInchiKey(mol)
    except Exception:
        return ""


def rdkit_formula(mol) -> str:
    try:
        return rdMolDescriptors.CalcMolFormula(mol)
    except Exception:
        return ""


def rdkit_ring_count(mol) -> int:
    try:
        return rdMolDescriptors.CalcNumRings(mol)
    except Exception:
        return -1


def rdkit_aromatic_n(mol) -> int:
    try:
        return sum(
            1 for a in mol.GetAtoms() if a.GetSymbol() == "N" and a.GetIsAromatic()
        )
    except Exception:
        return -1


def rdkit_pattern_count(mol, smarts: str) -> int:
    try:
        patt = Chem.MolFromSmarts(smarts)
        if patt is None:
            return -1
        return len(mol.GetSubstructMatches(patt))
    except Exception:
        return -1


def rdkit_tanimoto(mol_a, mol_b) -> float:
    try:
        fp_a = AllChem.GetMorganFingerprintAsBitVect(mol_a, 2, nBits=2048)
        fp_b = AllChem.GetMorganFingerprintAsBitVect(mol_b, 2, nBits=2048)
        return float(DataStructs.TanimotoSimilarity(fp_a, fp_b))
    except Exception:
        return 0.0


# ---------------------------------------------------------------------------
# Open Babel CLI fallback (used only if RDKit is unavailable).
# ---------------------------------------------------------------------------
def obabel_inchikey(path: Path) -> str:
    try:
        result = subprocess.run(
            ["obabel", str(path), "-oinchikey"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode != 0:
            return ""
        return result.stdout.strip().splitlines()[0].strip() if result.stdout.strip() else ""
    except Exception:
        return ""


def obabel_inchikey_from_smiles(smiles: str) -> str:
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".smi", delete=False) as handle:
            handle.write(smiles + "\n")
            smi_path = handle.name
        result = subprocess.run(
            ["obabel", smi_path, "-oinchikey"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode != 0:
            return ""
        return result.stdout.strip().splitlines()[0].strip() if result.stdout.strip() else ""
    except Exception:
        return ""


def structure_identity(detail: dict[str, Any], checks: dict[str, bool]) -> float:
    detail["rdkit_available"] = RDKIT_AVAILABLE
    detail["reference"] = {
        "inchikey": REFERENCE_INCHIKEY,
        "smiles": REFERENCE_SMILES,
    }

    if not OUTPUT.is_file():
        checks["output_exists"] = False
        checks["output_parses"] = False
        checks["output_is_molfile"] = False
        return 0.0
    checks["output_exists"] = True

    raw = safe_read(OUTPUT)
    checks["output_is_molfile"] = b"M  END" in raw or b"V2000" in raw or b"V3000" in raw

    if RDKIT_AVAILABLE:
        return _identity_rdkit(detail, checks)
    return _identity_obabel(detail, checks)


def _identity_rdkit(detail: dict[str, Any], checks: dict[str, bool]) -> float:
    cand = rdkit_mol_from_molfile(OUTPUT)
    ref = rdkit_mol_from_smiles(REFERENCE_SMILES)
    checks["output_parses"] = cand is not None
    if cand is None or ref is None:
        return 0.0

    cand_key = rdkit_inchikey(cand)
    detail["candidate_inchikey"] = cand_key
    detail["candidate_smiles"] = Chem.MolToSmiles(cand) if cand else ""

    exact_key = bool(cand_key) and cand_key == REFERENCE_INCHIKEY
    first_block = bool(cand_key) and inchikey_first_block(cand_key) == inchikey_first_block(
        REFERENCE_INCHIKEY
    )
    detail["inchikey_exact_match"] = exact_key
    detail["inchikey_first_block_match"] = first_block

    if exact_key or first_block:
        identity = 1.0
    else:
        identity = max(0.0, min(1.0, rdkit_tanimoto(cand, ref)))
    detail["identity_or_tanimoto"] = identity

    # Reference descriptors are derived from the reference molecule itself so the
    # sub-scores adapt to any target (no hardcoded per-molecule counts).
    cand_formula = rdkit_formula(cand)
    cand_rings = rdkit_ring_count(cand)
    cand_arom_n = rdkit_aromatic_n(cand)
    cand_carbonyl = rdkit_pattern_count(cand, "[CX3]=[OX1]")
    cand_methyl = rdkit_pattern_count(cand, "[CH3]")

    ref_formula = rdkit_formula(ref)
    ref_rings = rdkit_ring_count(ref)
    ref_arom_n = rdkit_aromatic_n(ref)
    ref_carbonyl = rdkit_pattern_count(ref, "[CX3]=[OX1]")
    ref_methyl = rdkit_pattern_count(ref, "[CH3]")

    subchecks = {
        "formula_match": cand_formula == ref_formula,
        "ring_count_match": cand_rings == ref_rings,
        "aromatic_n_match": cand_arom_n == ref_arom_n,
        "carbonyl_count_match": cand_carbonyl == ref_carbonyl,
        "methyl_count_match": cand_methyl == ref_methyl,
    }
    detail["substructure_checks"] = subchecks
    detail["candidate_descriptors"] = {
        "formula": cand_formula,
        "ring_count": cand_rings,
        "aromatic_n": cand_arom_n,
        "carbonyl_count": cand_carbonyl,
        "methyl_count": cand_methyl,
    }
    detail["reference_descriptors"] = {
        "formula": ref_formula,
        "ring_count": ref_rings,
        "aromatic_n": ref_arom_n,
        "carbonyl_count": ref_carbonyl,
        "methyl_count": ref_methyl,
    }

    sub_values = [1.0 if v else 0.0 for v in subchecks.values()]
    sub_mean = sum(sub_values) / len(sub_values) if sub_values else 0.0
    detail["substructure_mean"] = sub_mean

    final = 0.6 * identity + 0.4 * sub_mean
    return max(0.0, min(1.0, final))


def _identity_obabel(detail: dict[str, Any], checks: dict[str, bool]) -> float:
    cand_key = obabel_inchikey(OUTPUT)
    detail["candidate_inchikey"] = cand_key
    checks["output_parses"] = bool(cand_key)
    if not cand_key:
        return 0.0

    exact_key = cand_key == REFERENCE_INCHIKEY
    first_block = inchikey_first_block(cand_key) == inchikey_first_block(REFERENCE_INCHIKEY)
    detail["inchikey_exact_match"] = exact_key
    detail["inchikey_first_block_match"] = first_block
    detail["substructure_checks"] = {"note": "RDKit unavailable; substructure checks skipped"}

    if exact_key or first_block:
        return 1.0
    return 0.0


def main() -> int:
    checks: dict[str, bool] = {}
    detail: dict[str, Any] = {}
    scores: dict[str, float] = {}

    identity_score = structure_identity(detail, checks)
    scores["structure_identity"] = identity_score

    exact_reference = (
        OUTPUT.is_file()
        and REFERENCE_OUTPUT.is_file()
        and safe_read(OUTPUT) == safe_read(REFERENCE_OUTPUT)
    )
    detail["exact_hidden_reference_match"] = exact_reference
    if exact_reference:
        scores["structure_identity"] = 1.0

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
