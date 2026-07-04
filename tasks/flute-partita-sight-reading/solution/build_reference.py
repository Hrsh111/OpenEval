#!/usr/bin/env python3
"""Deterministically build the flute-partita sight-reading reference assets.

This script MUST be run inside the task image (where ``lilypond``,
``pdftoppm`` (poppler-utils), ``music21`` and ``musescore3`` are installed). It
is deterministic: given the committed public-domain LilyPond source it always
produces the same ground-truth MIDI, the same reference note list, the same
MusicXML oracle answer, and the same rendered score PNG.

What it does
------------
1. Runs LilyPond on the REAL ``bwv1013.ly`` (J. S. Bach, Partita in A minor for
   solo flute, BWV 1013, Mutopia Project, public domain) to emit MIDI:
       lilypond -dno-point-and-click -o /tmp/bwv1013out <bwv1013.ly>
   The source contains four ``\\score { ... \\midi {} }`` blocks (one per
   movement); LilyPond emits one ``.midi`` per block. We glob and sort and pick
   the FIRST one -- the first movement (Allemande), which is the opening shown on
   page 1 of the PDF.
2. music21: parse that MIDI, take part index 0 (the flute), take the first
   ``NUM_MEASURES`` measures (default 2), build the ordered (midi_pitch,
   quarterLength) note list. Writes ``score_reference.musicxml`` (the oracle
   answer) and ``reference_notes.json``.
3. Renders the agent-visible image: page 1 of the REAL PDF via
       pdftoppm -png -r 150 -f 1 -l 1 <bwv1013-a4.pdf> <out>
   and moves the produced page into place as ``score.png`` -- the agent SEES the
   real published engraving, not a synthetic render.
4. Copies ``reference_notes.json`` + ``score_reference.musicxml`` into
   ``tests/clean/`` (as ``reference_notes.json`` + ``reference_score.musicxml``)
   for the verifier.

The ground truth is derived from the SAME LilyPond source that engraves the PDF,
so the PDF the agent reads and the graded note list are mutually consistent.

Path assumptions
----------------
The script prefers in-image staged paths and falls back to in-repo paths:
  * LilyPond source / PDF: ``/mcp/resources/data/`` (image) else
    ``environment/resources/data/`` (repo).
  * Oracle MusicXML / notes JSON: written to ``/solution`` and ``/tests/clean``
    if those mounted dirs exist (image), else to the in-repo
    ``solution/`` and ``tests/clean/`` directories.
  * score.png: written to ``/mcp/resources/data/score.png`` if that dir is
    writable (image) else the in-repo ``environment/resources/data/``.

``NUM_MEASURES`` is the single documented knob (default 2).
"""
from __future__ import annotations

import glob
import json
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

import music21

# ---------------------------------------------------------------------------
# Configuration (the single deterministic knobs)
# ---------------------------------------------------------------------------
MELODY_PART_INDEX = 0  # The solo flute -- the only / top voice.
NUM_MEASURES = 2  # Opening two measures of continuous semiquaver runs (achievable yet hard).

HERE = Path(__file__).resolve().parent  # .../solution (in repo) or /solution (image)
TASK_ROOT = HERE.parent
REPO_RESOURCE_DATA = TASK_ROOT / "environment" / "resources" / "data"
REPO_TESTS_CLEAN = TASK_ROOT / "tests" / "clean"

# Source assets: prefer the in-image staged copy under /mcp.
LY_CANDIDATES = [
    Path("/mcp/resources/data/bwv1013.ly"),
    REPO_RESOURCE_DATA / "bwv1013.ly",
]
PDF_CANDIDATES = [
    Path("/mcp/resources/data/bwv1013-a4.pdf"),
    REPO_RESOURCE_DATA / "bwv1013-a4.pdf",
]

# Output dirs: prefer the in-image mounted dirs when present.
SOLUTION_DIR = Path("/solution") if Path("/solution").is_dir() else HERE
TESTS_CLEAN = Path("/tests/clean") if Path("/tests/clean").is_dir() else REPO_TESTS_CLEAN
# score.png lives with the other resources; prefer the in-image staged dir.
RESOURCE_DATA = (
    Path("/mcp/resources/data")
    if Path("/mcp/resources/data").is_dir()
    else REPO_RESOURCE_DATA
)

REFERENCE_MUSICXML = SOLUTION_DIR / "score_reference.musicxml"
REFERENCE_NOTES_JSON = SOLUTION_DIR / "reference_notes.json"
SCORE_PNG = RESOURCE_DATA / "score.png"

LILYPOND_OUT_BASE = Path("/tmp/bwv1013out")


def first_existing(candidates: list[Path], label: str) -> Path:
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        f"{label} not found in any of: " + ", ".join(str(p) for p in candidates)
    )


def ql_to_jsonable(quarter_length) -> float | str:
    """Represent a quarterLength exactly. Floats stay floats; tuplet fractions
    become strings like '1/3' so the verifier can reconstruct them precisely."""
    if isinstance(quarter_length, Fraction):
        if quarter_length.denominator == 1:
            return float(quarter_length.numerator)
        return f"{quarter_length.numerator}/{quarter_length.denominator}"
    return float(quarter_length)


def run_lilypond_to_midi(ly_path: Path) -> Path:
    """Run LilyPond on the real source and return the FIRST movement's MIDI."""
    lilypond = shutil.which("lilypond")
    if not lilypond:
        raise FileNotFoundError(
            "lilypond CLI not found; run this inside the task image."
        )
    # Clean any stale outputs so the glob is unambiguous.
    for stale in glob.glob(str(LILYPOND_OUT_BASE) + "*"):
        Path(stale).unlink(missing_ok=True)
    subprocess.run(
        [lilypond, "-dno-point-and-click", "-o", str(LILYPOND_OUT_BASE), str(ly_path)],
        check=True,
        cwd="/tmp",
    )
    midis = (
        glob.glob(str(LILYPOND_OUT_BASE) + "*.mid")
        + glob.glob(str(LILYPOND_OUT_BASE) + "*.midi")
    )
    if not midis:
        raise RuntimeError("LilyPond produced no MIDI output")
    # The first \score block (the Allemande, shown on PDF page 1) is written by
    # LilyPond to the UNSUFFIXED file ``<base>.midi``; subsequent movements get
    # ``<base>-1.midi``, ``<base>-2.midi``, ... NOTE: a plain alphabetical sort
    # is WRONG here because "-" (0x2d) sorts before "." (0x2e), so "<base>-1.midi"
    # would be chosen ahead of "<base>.midi". Prefer the exact unsuffixed file.
    base = LILYPOND_OUT_BASE.name
    for cand in (str(LILYPOND_OUT_BASE) + ".midi", str(LILYPOND_OUT_BASE) + ".mid"):
        if cand in midis:
            return Path(cand)
    # Fallback: choose the file whose suffix sorts lowest among the "-N" variants.
    def suffix_key(path: str) -> int:
        stem = Path(path).stem  # e.g. "bwv1013out-2"
        tail = stem[len(base):]  # "" or "-2"
        return int(tail.lstrip("-")) if tail.startswith("-") and tail[1:].isdigit() else -1
    return Path(sorted(midis, key=suffix_key)[0])


def extract_excerpt(midi_path: Path):
    """Return (music21 excerpt stream, list of (kind, pitch, ql) dicts)."""
    score = music21.converter.parse(str(midi_path))
    part = score.parts[MELODY_PART_INDEX]
    excerpt = part.measures(1, NUM_MEASURES)

    notes: list[dict] = []
    for element in excerpt.flatten().notesAndRests:
        ql = element.quarterLength
        if element.isRest:
            pitch = None
            kind = "rest"
        elif getattr(element, "isChord", False):
            # MIDI overlap artifact: take the highest sounding pitch.
            pitch = max(p.midi for p in element.pitches)
            kind = "note"
        else:
            pitch = element.pitch.midi
            kind = "note"
        notes.append({"kind": kind, "pitch": pitch, "ql": ql_to_jsonable(ql)})
    return excerpt, notes


def render_score_png(pdf_path: Path, png_path: Path) -> None:
    """Render page 1 of the REAL published PDF to PNG via pdftoppm."""
    pdftoppm = shutil.which("pdftoppm")
    if not pdftoppm:
        raise FileNotFoundError(
            "pdftoppm (poppler-utils) not found; run this inside the task image."
        )
    out_base = png_path.with_suffix("")  # strip .png -> .../score
    # pdftoppm writes <base>-1.png (or <base>-01.png) for page 1.
    for stale in glob.glob(str(out_base) + "-*.png"):
        Path(stale).unlink(missing_ok=True)
    subprocess.run(
        [pdftoppm, "-png", "-r", "150", "-f", "1", "-l", "1", str(pdf_path), str(out_base)],
        check=True,
    )
    produced = sorted(glob.glob(str(out_base) + "-*.png"))
    if not produced:
        raise RuntimeError("pdftoppm produced no PNG output")
    shutil.move(produced[0], str(png_path))
    for leftover in produced[1:]:
        Path(leftover).unlink(missing_ok=True)


def main() -> int:
    RESOURCE_DATA.mkdir(parents=True, exist_ok=True)
    SOLUTION_DIR.mkdir(parents=True, exist_ok=True)
    TESTS_CLEAN.mkdir(parents=True, exist_ok=True)

    ly_path = first_existing(LY_CANDIDATES, "bwv1013.ly")
    pdf_path = first_existing(PDF_CANDIDATES, "bwv1013-a4.pdf")

    midi_path = run_lilypond_to_midi(ly_path)
    excerpt, notes = extract_excerpt(midi_path)

    excerpt.write("musicxml", fp=str(REFERENCE_MUSICXML))
    REFERENCE_NOTES_JSON.write_text(
        json.dumps(
            {
                "source": "bwv1013.ly (BWV 1013, Mutopia Project, public domain)",
                "movement": "Allemande (first \\score block)",
                "midi_file": midi_path.name,
                "melody_part_index": MELODY_PART_INDEX,
                "num_measures": NUM_MEASURES,
                "notes": notes,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # Copy oracle + ground truth into the verifier's clean directory.
    shutil.copy2(REFERENCE_MUSICXML, TESTS_CLEAN / "reference_score.musicxml")
    shutil.copy2(REFERENCE_NOTES_JSON, TESTS_CLEAN / "reference_notes.json")

    render_score_png(pdf_path, SCORE_PNG)

    print("Reference build complete:")
    print(f"  LilyPond:  {ly_path}")
    print(f"  MIDI:      {midi_path}")
    print(f"  MusicXML:  {REFERENCE_MUSICXML}")
    print(f"  Notes JSON:{REFERENCE_NOTES_JSON} ({len(notes)} elements)")
    print(f"  PDF:       {pdf_path}")
    print(f"  PNG:       {SCORE_PNG}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
