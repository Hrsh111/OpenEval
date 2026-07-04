#!/usr/bin/env python3
"""Regenerate the phylogenetic-tree task assets from public NCBI data.

This documents EXACTLY how the committed assets were produced. It REQUIRES
internet access (it queries NCBI Entrez) plus the external tools `mafft` and
`FastTree`/`fasttree`, and the Python package Biopython. The assets committed in
this task (`environment/resources/data/sequences.fasta` and
`solution/fasttree_cytb.nwk`) are ALREADY REAL NCBI data; you only need to run
this if you want to rebuild them from scratch.

Pipeline:
  1. Entrez.efetch each mitogenome accession (GenBank format).
  2. Extract the cytochrome b (CYTB / "cob") CDS from each record with Biopython.
  3. Write the unaligned CDS to sequences.fasta with the common species names as
     headers.
  4. Align with mafft.
  5. Build a tree with FastTree (nucleotide, GTR) -> fasttree_cytb.nwk.

The canonical species tree used as the verifier ground truth is, by construction,
topologically identical to this FastTree tree:

  REFERENCE_NEWICK = "((((Human,Chimpanzee),Gorilla),Orangutan),((Mouse,Rat),(Dog,Cat)));"

Usage (with internet):
    pip install biopython
    # ensure `mafft` and `FastTree` are on PATH
    python3 build_reference.py --email you@example.com
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

# Common species name -> RefSeq mitogenome accession.
ACCESSIONS = {
    "Human": "NC_012920.1",
    "Chimpanzee": "NC_001643.1",
    "Gorilla": "NC_001645.1",
    "Orangutan": "NC_001646.1",
    "Mouse": "NC_005089.1",
    "Rat": "NC_001665.2",
    "Dog": "NC_002008.4",
    "Cat": "NC_001700.1",
}

# Gene-qualifier synonyms used across mitogenome annotations for cytochrome b.
CYTB_NAMES = {"cytb", "cob", "cytochrome b", "mt-cyb"}

REFERENCE_NEWICK = "((((Human,Chimpanzee),Gorilla),Orangutan),((Mouse,Rat),(Dog,Cat)));"

HERE = Path(__file__).resolve().parent
RESOURCES = HERE.parent / "environment" / "resources" / "data"
SEQUENCES_FASTA = RESOURCES / "sequences.fasta"
FASTTREE_NWK = HERE / "fasttree_cytb.nwk"
REFERENCE_NWK = HERE / "reference_tree.nwk"


def extract_cytb(record) -> str | None:
    """Return the CYTB CDS nucleotide string from a Biopython SeqRecord, or None."""
    for feat in record.features:
        if feat.type != "CDS":
            continue
        names = []
        for key in ("gene", "product", "gene_synonym"):
            names.extend(v.lower() for v in feat.qualifiers.get(key, []))
        if any(any(c in n for c in CYTB_NAMES) for n in names):
            return str(feat.extract(record.seq))
    return None


def fetch_sequences(email: str) -> dict[str, str]:
    from Bio import Entrez, SeqIO  # type: ignore

    Entrez.email = email
    out: dict[str, str] = {}
    for species, acc in ACCESSIONS.items():
        with Entrez.efetch(db="nucleotide", id=acc, rettype="gb", retmode="text") as handle:
            record = SeqIO.read(handle, "genbank")
        cytb = extract_cytb(record)
        if not cytb:
            raise RuntimeError(f"Could not find CYTB CDS in {acc} ({species})")
        out[species] = cytb
        print(f"  {species:12s} {acc}  CYTB length={len(cytb)} bp")
    return out


def write_fasta(seqs: dict[str, str], path: Path) -> None:
    lines = []
    for species, seq in seqs.items():
        lines.append(f">{species}")
        for i in range(0, len(seq), 70):
            lines.append(seq[i : i + 70])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {path}")


def run_tool(cmd: list[str], stdout_path: Path | None = None) -> None:
    print("  $ " + " ".join(cmd))
    if stdout_path is not None:
        with stdout_path.open("w", encoding="utf-8") as fh:
            subprocess.run(cmd, check=True, stdout=fh)
    else:
        subprocess.run(cmd, check=True)


def fasttree_binary() -> str:
    from shutil import which

    for name in ("FastTree", "fasttree", "FastTreeMP"):
        if which(name):
            return name
    raise RuntimeError("FastTree not found on PATH")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True, help="NCBI Entrez requires an email")
    args = parser.parse_args()

    print("Fetching mitogenomes and extracting CYTB CDS from NCBI...")
    seqs = fetch_sequences(args.email)
    write_fasta(seqs, SEQUENCES_FASTA)

    aligned = HERE / "cytb_aligned.fasta"
    print("Aligning with mafft...")
    run_tool(["mafft", "--auto", str(SEQUENCES_FASTA)], stdout_path=aligned)

    print("Building tree with FastTree...")
    run_tool([fasttree_binary(), "-nt", "-gtr", str(aligned)], stdout_path=FASTTREE_NWK)
    print(f"Wrote {FASTTREE_NWK}")

    REFERENCE_NWK.write_text(REFERENCE_NEWICK + "\n", encoding="utf-8")
    print(f"Wrote canonical reference {REFERENCE_NWK}")
    print(
        "\nNOTE: confirm the FastTree topology matches REFERENCE_NEWICK; the\n"
        "verifier scores against the canonical species tree."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
