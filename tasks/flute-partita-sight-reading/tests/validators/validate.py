#!/usr/bin/env python3
"""Deterministic COMBO verifier for the flute-partita sight-reading task.

Two scored components, blended into ``transcription_combo``:

  * note_accuracy: parse /workspace/score.musicxml with music21 -> ordered
    (pitch, ql) list; compare position-by-position to the hidden ground truth in
    /tests/clean/reference_notes.json. 1.0 for pitch+duration, 0.5 for
    pitch-only, 0 otherwise; divided by max(len_ref, len_cand). Spiky per-note
    detail is kept.
  * audio_match: render BOTH the agent's score.musicxml AND the reference
    /tests/clean/reference_score.musicxml to WAV with musescore3, then compute a
    light waveform similarity = blend of Pearson correlation + duration ratio +
    RMS ratio (each clamped to [0,1]). If rendering fails, audio_match = 0 but we
    do NOT crash.

    scores["transcription_combo"] = 0.85*note_accuracy + 0.15*audio_match

An exact byte-equal match to the reference MusicXML shortcuts combo -> 1.0.

Human-listenable/viewable artifacts are also produced: agent_score.mp3 /
agent_score.pdf / reference.mp3 / reference.pdf are written into /workspace so
test.sh can copy them to /logs/artifacts.
"""
from __future__ import annotations

import glob
import json
import math
import shutil
import subprocess
import wave
from fractions import Fraction
from pathlib import Path
from typing import Any

WORKSPACE = Path("/workspace")
OUTPUT = WORKSPACE / "score.musicxml"
REFERENCE_MUSICXML = Path("/tests/clean/reference_score.musicxml")
REFERENCE_NOTES_JSON = Path("/tests/clean/reference_notes.json")

# Human artifacts written here for test.sh to copy into /logs/artifacts.
AGENT_MP3 = WORKSPACE / "agent_score.mp3"
AGENT_PDF = WORKSPACE / "agent_score.pdf"
REFERENCE_MP3 = WORKSPACE / "reference.mp3"
REFERENCE_PDF = WORKSPACE / "reference.pdf"

# A duration counts as matching if it is within this fraction of the reference
# duration (in quarter lengths). Small tolerance to absorb float noise only.
DURATION_TOLERANCE = 0.05

NOTE_WEIGHT = 0.85
AUDIO_WEIGHT = 0.15


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------
def safe_read(path: Path) -> bytes:
    try:
        with path.open("rb") as handle:
            return handle.read()
    except Exception:
        return b""


def parse_ql(value: Any) -> float:
    if isinstance(value, str) and "/" in value:
        return float(Fraction(value))
    try:
        return float(value)
    except Exception:
        return 0.0


def find_musescore() -> str | None:
    return (
        shutil.which("musescore3")
        or shutil.which("mscore3")
        or shutil.which("musescore")
        or shutil.which("mscore")
    )


def find_ffmpeg() -> str | None:
    return shutil.which("ffmpeg")


# ---------------------------------------------------------------------------
# Note-accuracy scoring (mirrors the cloned task verbatim)
# ---------------------------------------------------------------------------
def load_reference() -> list[tuple[int | None, float]]:
    """Reference (pitch, ql) list. Prefer the embedded JSON; fall back to the
    reference MusicXML if the JSON is missing."""
    if REFERENCE_NOTES_JSON.is_file():
        data = json.loads(REFERENCE_NOTES_JSON.read_text(encoding="utf-8"))
        out: list[tuple[int | None, float]] = []
        for entry in data.get("notes", []):
            pitch = entry.get("pitch")
            out.append((int(pitch) if pitch is not None else None, parse_ql(entry.get("ql"))))
        return out
    return parse_musicxml(REFERENCE_MUSICXML)


def parse_musicxml(path: Path) -> list[tuple[int | None, float]]:
    """Flatten a MusicXML file into an ordered (pitch, ql) list. Chords collapse
    to their highest sounding pitch; rests use pitch None."""
    import music21

    score = music21.converter.parse(str(path))
    out: list[tuple[int | None, float]] = []
    for element in score.flatten().notesAndRests:
        ql = float(element.quarterLength)
        if element.isRest:
            out.append((None, ql))
        elif getattr(element, "isChord", False):
            out.append((max(p.midi for p in element.pitches), ql))
        else:
            out.append((element.pitch.midi, ql))
    return out


def duration_matches(a: float, b: float) -> bool:
    return abs(a - b) <= max(DURATION_TOLERANCE, DURATION_TOLERANCE * max(abs(a), abs(b)))


def _pair_score(ref: tuple[int | None, float], cand: tuple[int | None, float]) -> float:
    rp, rq = ref
    cp, cq = cand
    if rp == cp and duration_matches(rq, cq):
        return 1.0
    if rp == cp:
        return 0.5
    return 0.0


def score_alignment(
    reference: list[tuple[int | None, float]],
    candidate: list[tuple[int | None, float]],
    detail: dict[str, Any],
) -> float:
    """Order-preserving weighted alignment (Needleman-Wunsch with zero gap
    penalty == weighted LCS). Finds the best monotonic matching of reference
    notes to candidate notes, normalized by the REFERENCE length.

    This is fair where strict index comparison was not:
      * one inserted/missing note no longer cascades through the whole sequence;
      * transcribing EXTRA notes past the graded excerpt never lowers the score
        (extra candidate notes are skipped for free, denominator is len_ref).
    The number returned == fraction of the target notes actually captured.
    """
    R = len(reference)
    C = len(candidate)
    if R == 0:
        return 0.0

    # dp[i][j] = best total match score aligning reference[:i] with candidate[:j].
    dp = [[0.0] * (C + 1) for _ in range(R + 1)]
    bt = [[0] * (C + 1) for _ in range(R + 1)]  # 0=diag(match), 1=skip ref, 2=skip cand
    for i in range(1, R + 1):
        for j in range(1, C + 1):
            diag = dp[i - 1][j - 1] + _pair_score(reference[i - 1], candidate[j - 1])
            up = dp[i - 1][j]      # skip a reference note (missing in candidate)
            left = dp[i][j - 1]    # skip a candidate note (extra / inserted)
            best, move = diag, 0
            if up > best:
                best, move = up, 1
            if left > best:
                best, move = left, 2
            dp[i][j] = best
            bt[i][j] = move

    # Backtrack to attribute matches to each reference note (in ref order).
    matched: dict[int, tuple[int, float]] = {}
    i, j = R, C
    while i > 0 and j > 0:
        if bt[i][j] == 0:
            s = _pair_score(reference[i - 1], candidate[j - 1])
            if s > 0:
                matched[i - 1] = (j - 1, s)
            i -= 1
            j -= 1
        elif bt[i][j] == 1:
            i -= 1
        else:
            j -= 1

    per_note: list[dict[str, Any]] = []
    for idx in range(R):
        ref_pitch, ref_ql = reference[idx]
        if idx in matched:
            cj, s = matched[idx]
            cand_pitch, cand_ql = candidate[cj]
            per_note.append({"index": idx, "ref": [ref_pitch, ref_ql],
                             "cand": [cand_pitch, cand_ql], "aligned_to": cj,
                             "pitch_match": ref_pitch == cand_pitch,
                             "duration_match": duration_matches(ref_ql, cand_ql),
                             "score": s})
        else:
            per_note.append({"index": idx, "ref": [ref_pitch, ref_ql], "cand": None,
                             "aligned_to": None, "pitch_match": False,
                             "duration_match": False, "score": 0.0})

    total = dp[R][C]
    detail["per_note"] = per_note
    detail["len_reference"] = R
    detail["len_candidate"] = C
    detail["matched_positions"] = len(matched)
    detail["extra_candidate_notes"] = max(0, C - len(matched))
    detail["alignment"] = "needleman_wunsch_gap0_norm_by_reference"
    return total / R


# ---------------------------------------------------------------------------
# Audio helpers (copied from the audacity comparative-track validator)
# ---------------------------------------------------------------------------
def safe_read_limit(path: Path, limit: int | None = None) -> bytes:
    try:
        with path.open("rb") as handle:
            return handle.read() if limit is None else handle.read(limit)
    except Exception:
        return b""


def read_wav(path: Path) -> tuple[int, list[float], dict[str, Any]]:
    info: dict[str, Any] = {"exists": path.is_file()}
    if not path.is_file():
        return 0, [], info
    try:
        info["size"] = path.stat().st_size
        with wave.open(str(path), "rb") as wav:
            channels = wav.getnchannels()
            width = wav.getsampwidth()
            rate = wav.getframerate()
            frames = wav.getnframes()
            raw = wav.readframes(frames)
        info.update(
            {
                "channels": channels,
                "sample_width": width,
                "sample_rate": rate,
                "frames": frames,
                "duration_sec": frames / float(rate or 1),
                "readable": True,
            }
        )
    except Exception as exc:
        info["readable"] = False
        info["error"] = type(exc).__name__
        return 0, [], info

    samples: list[float] = []
    if width != 2 or channels <= 0:
        info["unsupported_format"] = True
        return rate, samples, info
    for offset in range(0, len(raw), width * channels):
        vals = []
        for ch in range(channels):
            start = offset + ch * width
            vals.append(int.from_bytes(raw[start : start + width], "little", signed=True) / 32768.0)
        samples.append(sum(vals) / len(vals))
    return rate, samples, info


def resample_linear(samples: list[float], src_rate: int, dst_rate: int) -> list[float]:
    if src_rate == dst_rate or not samples:
        return samples
    duration = len(samples) / float(src_rate)
    count = max(1, int(round(duration * dst_rate)))
    out: list[float] = []
    for i in range(count):
        pos = i * (len(samples) - 1) / max(count - 1, 1)
        left = int(math.floor(pos))
        right = min(left + 1, len(samples) - 1)
        frac = pos - left
        out.append(samples[left] * (1.0 - frac) + samples[right] * frac)
    return out


def rms(values: list[float]) -> float:
    if not values:
        return 0.0
    return math.sqrt(sum(v * v for v in values) / len(values))


def correlation(a: list[float], b: list[float]) -> float:
    n = min(len(a), len(b))
    if n < 2:
        return 0.0
    a = a[:n]
    b = b[:n]
    ma = sum(a) / n
    mb = sum(b) / n
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((x - mb) ** 2 for x in b)
    if va <= 1e-12 or vb <= 1e-12:
        return 0.0
    return sum((a[i] - ma) * (b[i] - mb) for i in range(n)) / math.sqrt(va * vb)


# ---------------------------------------------------------------------------
# MuseScore rendering for audio + human artifacts
# ---------------------------------------------------------------------------
def find_soundfont() -> str | None:
    for cand in (
        "/usr/share/sounds/sf2/FluidR3_GM.sf2",
        "/usr/share/sounds/sf2/default-GM.sf2",
        "/usr/share/sounds/sf3/FluidR3_GM.sf3",
        "/usr/share/soundfonts/FluidR3_GM.sf2",
    ):
        if Path(cand).is_file():
            return cand
    hits = sorted(glob.glob("/usr/share/sounds/sf2/*.sf2") + glob.glob("/usr/share/sounds/sf3/*.sf3"))
    return hits[0] if hits else None


def musicxml_to_wav(musicxml: Path, wav_path: Path) -> bool:
    """Render MusicXML -> WAV WITHOUT MuseScore: music21 writes MIDI in-process
    (fast, never hangs), then fluidsynth renders the MIDI to WAV with a bundled
    soundfont. Returns True on success; never raises."""
    if not musicxml.is_file():
        return False
    fluidsynth = shutil.which("fluidsynth")
    soundfont = find_soundfont()
    if not fluidsynth or not soundfont:
        return False
    midi_path = wav_path.with_suffix(".mid")
    try:
        import music21

        score = music21.converter.parse(str(musicxml))
        score.write("midi", fp=str(midi_path))
    except Exception:
        return False
    try:
        subprocess.run(
            [fluidsynth, "-ni", "-F", str(wav_path), "-r", "44100", soundfont, str(midi_path)],
            check=True,
            capture_output=True,
            timeout=90,
        )
    except Exception:
        return False
    return wav_path.is_file()


def musescore_pdf(musicxml: Path, out_path: Path) -> bool:
    """Best-effort PDF render via musescore3 (offscreen, short timeout). PDF is a
    human-review nicety only and never affects scoring; failure is silently OK."""
    musescore = find_musescore()
    if not musescore or not musicxml.is_file():
        return False
    try:
        subprocess.run(
            [musescore, "-o", str(out_path), str(musicxml)],
            check=True,
            capture_output=True,
            timeout=60,
            env={"QT_QPA_PLATFORM": "offscreen", "HOME": "/tmp", "PATH": "/usr/bin:/bin"},
        )
    except Exception:
        return False
    return out_path.is_file()


def to_mp3(wav_path: Path, mp3_path: Path) -> bool:
    ffmpeg = find_ffmpeg()
    if not ffmpeg or not wav_path.is_file():
        return False
    try:
        subprocess.run(
            [ffmpeg, "-y", "-i", str(wav_path), str(mp3_path)],
            check=True,
            capture_output=True,
            timeout=60,
        )
    except Exception:
        return False
    return mp3_path.is_file()


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def audio_match(detail: dict[str, Any]) -> float:
    """Render agent + reference scores to WAV via musescore3 and blend a light
    waveform similarity. Returns 0 (without crashing) if rendering is impossible.
    Also writes mp3 + pdf human artifacts as a side effect."""
    sub: dict[str, Any] = {}
    detail["audio"] = sub

    agent_wav = Path("/tmp/agent.wav")
    reference_wav = Path("/tmp/reference.wav")
    agent_ok = musicxml_to_wav(OUTPUT, agent_wav)
    reference_ok = musicxml_to_wav(REFERENCE_MUSICXML, reference_wav)
    sub["agent_wav_rendered"] = agent_ok
    sub["reference_wav_rendered"] = reference_ok

    # Human artifacts (best-effort; never affect scoring).
    if agent_ok:
        to_mp3(agent_wav, AGENT_MP3)
    if reference_ok:
        to_mp3(reference_wav, REFERENCE_MP3)
    musescore_pdf(OUTPUT, AGENT_PDF)
    musescore_pdf(REFERENCE_MUSICXML, REFERENCE_PDF)

    if not (agent_ok and reference_ok):
        sub["reason"] = "rendering_failed"
        return 0.0

    ref_rate, ref_samples, ref_info = read_wav(reference_wav)
    agent_rate, agent_samples, agent_info = read_wav(agent_wav)
    sub["reference_wav"] = ref_info
    sub["agent_wav"] = agent_info
    if not ref_samples or not agent_samples or ref_rate <= 0 or agent_rate <= 0:
        sub["reason"] = "unreadable_wav"
        return 0.0

    agent_samples = resample_linear(agent_samples, agent_rate, ref_rate)
    n = min(len(ref_samples), len(agent_samples))
    ref_aligned = ref_samples[:n]
    agent_aligned = agent_samples[:n]

    corr = clamp01(correlation(ref_aligned, agent_aligned))
    len_ref = len(ref_samples)
    len_agent = len(agent_samples)
    duration_ratio = clamp01(min(len_ref, len_agent) / max(len_ref, len_agent, 1))
    ref_rms = rms(ref_aligned)
    agent_rms = rms(agent_aligned)
    rms_ratio = clamp01(min(ref_rms, agent_rms) / max(ref_rms, agent_rms, 1e-9))

    sub["subscores"] = {
        "correlation": corr,
        "duration_ratio": duration_ratio,
        "rms_ratio": rms_ratio,
    }
    value = 0.6 * corr + 0.25 * duration_ratio + 0.15 * rms_ratio
    return clamp01(value)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> int:
    checks: dict[str, bool] = {}
    detail: dict[str, Any] = {}
    scores: dict[str, float] = {}

    checks["output_exists"] = OUTPUT.is_file()

    reference = load_reference()
    detail["reference_count"] = len(reference)

    candidate: list[tuple[int | None, float]] = []
    parsed = False
    if OUTPUT.is_file():
        try:
            candidate = parse_musicxml(OUTPUT)
            parsed = True
        except Exception as exc:
            detail["parse_error"] = type(exc).__name__
    checks["output_parses"] = parsed
    checks["has_notes"] = any(p is not None for p, _ in candidate)

    if parsed and reference:
        note_accuracy = score_alignment(reference, candidate, detail)
    else:
        note_accuracy = 0.0

    # Audio match always attempted (writes human artifacts); never crashes.
    audio = audio_match(detail)

    scores["note_accuracy"] = note_accuracy
    scores["audio_match"] = audio
    detail["note_accuracy"] = note_accuracy
    detail["audio_match"] = audio

    combo = NOTE_WEIGHT * note_accuracy + AUDIO_WEIGHT * audio

    exact_reference = (
        OUTPUT.is_file()
        and REFERENCE_MUSICXML.is_file()
        and safe_read(OUTPUT) == safe_read(REFERENCE_MUSICXML)
    )
    detail["exact_hidden_reference_match"] = exact_reference
    if exact_reference:
        combo = 1.0

    scores["transcription_combo"] = combo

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
