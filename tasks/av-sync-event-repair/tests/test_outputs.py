"""Verifier for av-sync-event-repair (JSON-scored, deterministic).

The solver inspects /app/data/source.mp4 (a short clip whose audio is misaligned
with the visible events) and writes /app/output/sync_events.json: each event's
visible time, audio time, per-event correction, plus a global + piecewise offset
model. It may ALSO write an optional repaired /app/output/output.mp4.

Scoring (the JSON is the deliverable; each event's correction is checked
separately, so a single global audio shift that only fixes part of the clip is
provably wrong elsewhere -- not gameable):
  15%  event detection   - count (F1) + ordering + label, reflecting completeness
  40%  timing            - visible/audio/(cross-modal)correction, correction-weighted
  30%  sync model        - mostly the piecewise schedule (global of a sign-flipping
                           schedule is ~0 and barely counts)
  10%  schema            - valid JSON + required fields + sane ranges
   5%  repaired-media    - OPTIONAL sanity bonus: a valid, source-faithful
                           output.mp4. Missing mp4 -> the 5% is renormalised away
                           (the JSON-only oracle still reaches 1.0); it can never
                           dominate. Not measured per-event (that is brittle).

Cross-modal quantities (correction + piecewise) dominate, so a single-modality
attempt scores well under 0.5. Deterministic and offline. Needs python3 + ffmpeg.
"""
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

REF_DIR = Path(os.environ.get("REFERENCE_DIR", str(Path(__file__).parent / "reference")))
EXPECTED = REF_DIR / "expected_sync_events.json"
OUTPUT_JSON = Path(os.environ.get("OUTPUT_JSON", "/app/output/sync_events.json"))
OUTPUT_MP4 = Path(os.environ.get("OUTPUT_MP4", "/app/output/output.mp4"))
SOURCE = Path(os.environ.get("SOURCE_MP4", "/app/data/source.mp4"))
BREAKDOWN = Path(os.environ.get("BREAKDOWN_JSON", "/logs/verifier/artifacts/sync_score_breakdown.json"))

W_EVENT, W_TIMING, W_SYNC, W_SCHEMA, W_MEDIA = 0.15, 0.40, 0.30, 0.10, 0.05
TW_VISIBLE, TW_AUDIO, TW_CORRECTION = 0.25, 0.20, 0.55
SR = 48000
ALLOWED_LABELS = {"impact", "horn", "machine_pulse", "splash", "ignition", "door_slam", "unknown_event"}
PERCUSSIVE = {"impact", "door_slam", "machine_pulse"}
REQUIRED_EVENT_FIELDS = ["id", "label", "visible_time_sec", "audio_time_sec", "correction_ms"]
MATCH_GATE_S = 1.0


# --------------------------------------------------------------- small helpers
def ramp_ms(err_ms):
    a = abs(err_ms)
    if a <= 100:
        return 1.0
    if a <= 300:
        return 1.0 - 0.5 * (a - 100) / 200.0
    if a <= 500:
        return 0.5 - 0.5 * (a - 300) / 200.0
    return 0.0


def label_score(cand, ref):
    if cand == ref:
        return 1.0
    if cand == "unknown_event":
        return 0.25
    if cand in PERCUSSIVE and ref in PERCUSSIVE:
        return 0.5
    return 0.0


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def ffprobe_json(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json",
                          "-show_format", "-show_streams", str(path)],
                         capture_output=True, text=True)
    if out.returncode != 0:
        return None
    try:
        return json.loads(out.stdout)
    except Exception:
        return None


def media_duration(path, fallback):
    info = ffprobe_json(path)
    try:
        return float(info["format"]["duration"])
    except Exception:
        return fallback


def read_audio(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def onset_times(audio, hop=256, win=1024, rel=0.22, min_gap=0.25):
    if audio.size < win:
        return np.array([])
    window = np.hanning(win).astype(np.float32)
    prev = None
    flux = []
    for i in range((len(audio) - win) // hop):
        s = audio[i * hop:i * hop + win] * window
        mag = np.abs(np.fft.rfft(s))
        flux.append(0.0 if prev is None else float(np.maximum(mag - prev, 0).sum()))
        prev = mag
    flux = np.array(flux)
    if flux.max() <= 0:
        return np.array([])
    ft = (np.arange(len(flux)) * hop + win / 2) / SR
    thr = rel * flux.max()
    peaks, last = [], -9.0
    for i in range(1, len(flux) - 1):
        if flux[i] >= thr and flux[i] >= flux[i - 1] and flux[i] >= flux[i + 1] and ft[i] - last > min_gap:
            peaks.append(float(ft[i])); last = ft[i]
    return np.array(peaks)


def coarse_alignment(audio, refs):
    """Mean nearest-onset credit to the visible event times. Coarse on purpose -
    only used as a better-than-source GATE, never as the headline score."""
    onsets = onset_times(audio)
    if onsets.size == 0:
        return 0.0
    creds = []
    for r in refs:
        vt = r["visible_time_sec"]
        creds.append(ramp_ms((onsets[int(np.argmin(np.abs(onsets - vt)))] - vt) * 1000.0))
    return sum(creds) / len(creds)


def frame_gray(path, t, w=160, h=90):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(path),
                          "-frames:v", "1", "-vf", f"scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    if len(raw) < w * h:
        return None
    return np.frombuffer(raw[:w * h], np.uint8).astype(np.float32).reshape(h, w) / 255.0


def _ssim(a, b):
    ux, uy = a.mean(), b.mean(); vx, vy = a.var(), b.var()
    cov = ((a - ux) * (b - uy)).mean()
    c1, c2 = 0.01 ** 2, 0.03 ** 2
    den = (ux * ux + uy * uy + c1) * (vx + vy + c2)
    return float(((2 * ux * uy + c1) * (2 * cov + c2)) / den) if den > 0 else 1.0


def video_fidelity(out_mp4, src_mp4, dur):
    ssims = []
    for frac in (0.15, 0.35, 0.55, 0.75, 0.9):
        ga, gb = frame_gray(out_mp4, frac * dur), frame_gray(src_mp4, frac * dur)
        if ga is not None and gb is not None:
            ssims.append(_ssim(ga, gb))
    if not ssims:
        return 0.0, None
    m = sum(ssims) / len(ssims)
    return max(0.0, min(1.0, (m - 0.45) / (0.85 - 0.45))), round(m, 3)


# --------------------------------------------- optional repaired-clip sanity
def media_sanity(src_dur):
    """OPTIONAL bonus. Returns (score or None, breakdown). None => no output.mp4
    supplied (the 5% is renormalised away). 1.0 => a valid, source-faithful clip;
    0.0 => present but broken / wrong / not the real video. NOT measured per-event
    (coarse per-event sync measurement is brittle and gameable)."""
    bd = {"present": OUTPUT_MP4.is_file(), "valid": False, "video_fidelity": None}
    if not OUTPUT_MP4.is_file():
        bd["note"] = "no output.mp4 (optional; renormalised away)"
        return None, bd
    info = ffprobe_json(OUTPUT_MP4)
    streams = info.get("streams", []) if info else []
    has_v = any(s.get("codec_type") == "video" for s in streams)
    has_a = any(s.get("codec_type") == "audio" for s in streams)
    try:
        dur = float(info["format"]["duration"])
    except Exception:
        dur = 0.0
    if not (info and has_v and has_a and src_dur * 0.5 <= dur <= src_dur * 2.0):
        bd["note"] = f"invalid clip (video={has_v} audio={has_a} dur={dur:.2f})"
        return 0.0, bd
    vfac, mssim = video_fidelity(OUTPUT_MP4, SOURCE, min(dur, src_dur))
    bd["valid"] = True; bd["video_fidelity"], bd["mean_ssim"] = round(vfac, 3), mssim
    return (1.0 if vfac >= 0.5 else 0.0), bd


# ------------------------------------------------------------------ matching
def match_events(cands, refs):
    pairs = []
    for ci, c in enumerate(cands):
        cv = c.get("visible_time_sec")
        if not is_num(cv):
            continue
        for ri, r in enumerate(refs):
            dv = abs(cv - r["visible_time_sec"])
            if dv > MATCH_GATE_S:
                continue
            ca = c.get("audio_time_sec")
            da = abs(ca - r["audio_time_sec"]) if is_num(ca) else dv
            pairs.append((dv + 0.5 * da, ri, ci))
    pairs.sort()
    ur, uc, matches = set(), set(), []
    for cost, ri, ci in pairs:
        if ri in ur or ci in uc:
            continue
        ur.add(ri); uc.add(ci); matches.append((ri, ci))
    miss = [ri for ri in range(len(refs)) if ri not in ur]
    extra = [ci for ci in range(len(cands)) if ci not in uc]
    return matches, miss, extra


def offset_at(piecewise, t, global_ms):
    if isinstance(piecewise, list):
        for seg in piecewise:
            if isinstance(seg, dict):
                s, e, o = seg.get("start_sec"), seg.get("end_sec"), seg.get("offset_ms")
                if is_num(s) and is_num(e) and is_num(o) and s <= t <= e:
                    return float(o)
    return float(global_ms) if is_num(global_ms) else None


# ------------------------------------------------------------------- schema
def schema_eval(data, dur):
    checks, passed = 0, 0

    def chk(c):
        nonlocal checks, passed
        checks += 1
        passed += 1 if c else 0
    chk(isinstance(data, dict))
    events = data.get("events") if isinstance(data, dict) else None
    chk(isinstance(events, list) and len(events) > 0)
    chk(is_num(data.get("global_offset_ms")) if isinstance(data, dict) else False)
    chk(isinstance(data.get("piecewise_offsets"), list) if isinstance(data, dict) else False)
    chk(isinstance(data.get("summary"), str) and len(data.get("summary", "")) > 0
        if isinstance(data, dict) else False)
    if isinstance(events, list):
        for ev in events:
            if not isinstance(ev, dict):
                chk(False); continue
            chk(all(f in ev for f in REQUIRED_EVENT_FIELDS))
            chk(is_num(ev.get("visible_time_sec")) and is_num(ev.get("audio_time_sec")))
            chk(ev.get("label") in ALLOWED_LABELS)
            chk(0.0 <= float(ev.get("visible_time_sec", -1)) <= dur + 0.75
                if is_num(ev.get("visible_time_sec")) else False)
    return passed / checks if checks else 0.0


def garbage(data, dur):
    if not isinstance(data, dict):
        return "not a JSON object"
    events = data.get("events")
    if not isinstance(events, list) or len(events) == 0:
        return "empty or missing events list"
    nums = [e.get("visible_time_sec") for e in events if isinstance(e, dict) and is_num(e.get("visible_time_sec"))]
    if nums and len(events) > 1 and len(set(nums)) <= 1:
        return "all timestamps identical"
    if nums and len([v for v in nums if 0 <= v <= dur + 0.75]) / len(nums) < 0.5:
        return "majority of timestamps outside clip duration"
    return None


# ------------------------------------------------------------------------ main
def finish(bd, fail=None):
    if fail:
        bd.setdefault("notes", []).append(fail)
    try:
        BREAKDOWN.parent.mkdir(parents=True, exist_ok=True)
        BREAKDOWN.write_text(json.dumps(bd, indent=2))
    except Exception:
        pass
    print(json.dumps(bd, indent=2))
    print(f"Score: {bd['reward']:.4f}")


def main():
    bd = {"reward": 0.0, "event_detection_score": 0.0, "timing_score": 0.0,
          "sync_model_score": 0.0, "schema_score": 0.0, "media_sanity_score": 0.0,
          "matched_events": [], "missing_events": [], "extra_events": [], "media": {}, "notes": []}
    if not EXPECTED.is_file():
        finish(bd, "no reference")
        return
    ref = json.loads(EXPECTED.read_text())
    refs = ref["events"]
    dur = float(ref.get("meta", {}).get("duration_sec") or media_duration(SOURCE, 14.0))

    media, bd["media"] = media_sanity(dur)   # optional bonus; None => renormalise away
    bd["media_sanity_score"] = 0.0 if media is None else round(media, 4)

    if not OUTPUT_JSON.is_file():
        finish(bd, "missing sync_events.json")
        return
    try:
        data = json.loads(OUTPUT_JSON.read_text())
    except Exception as exc:
        finish(bd, f"invalid JSON: {exc}")
        return
    g = garbage(data, dur)
    if g is not None:
        bd["schema_score"] = round(schema_eval(data, dur), 4)
        finish(bd, f"garbage: {g}")
        return

    bd["schema_score"] = round(schema_eval(data, dur), 4)
    cands = [e for e in data["events"] if isinstance(e, dict)]
    matches, miss, extra = match_events(cands, refs)

    # event detection (count F1 + ordering + label), reflecting completeness
    R = len(matches) / len(refs)
    P = len(matches) / len(cands) if cands else 0.0
    f1 = (2 * P * R / (P + R)) if (P + R) > 0 else 0.0
    seq = [ri for ri, ci in sorted(matches, key=lambda m: cands[m[1]].get("visible_time_sec", 0))]
    inv = sum(1 for i in range(len(seq)) for j in range(i + 1, len(seq)) if seq[i] > seq[j])
    max_inv = len(seq) * (len(seq) - 1) / 2 if len(seq) > 1 else 1
    order = (1.0 - inv / max_inv) * R
    lab = sum(label_score(cands[ci].get("label"), refs[ri]["label"]) for ri, ci in matches) / len(refs)
    event_detection = 0.5 * f1 + 0.2 * order + 0.3 * lab

    # timing: visible + audio + (cross-modal) correction; correction is the solver's
    # reported value, or derived from its own times if absent.
    tcreds = []
    for ri, ci in matches:
        r, c = refs[ri], cands[ci]
        v_err = (c["visible_time_sec"] - r["visible_time_sec"]) * 1000.0
        a_err = (c["audio_time_sec"] - r["audio_time_sec"]) * 1000.0
        if is_num(c.get("correction_ms")):
            corr = c["correction_ms"]
        else:
            corr = (c["visible_time_sec"] - c["audio_time_sec"]) * 1000.0
        corr_err = corr - r["correction_ms"]
        t = TW_VISIBLE * ramp_ms(v_err) + TW_AUDIO * ramp_ms(a_err) + TW_CORRECTION * ramp_ms(corr_err)
        tcreds.append(t)
        bd["matched_events"].append({"expected_id": r["id"], "candidate_id": c.get("id"),
                                     "visible_error_ms": round(v_err, 1), "audio_error_ms": round(a_err, 1),
                                     "correction_error_ms": round(corr_err, 1),
                                     "label_score": round(label_score(c.get("label"), r["label"]), 2)})
    timing = sum(tcreds) / len(refs) if refs else 0.0
    bd["missing_events"] = [refs[ri]["id"] for ri in miss]
    bd["extra_events"] = [cands[ci].get("id", f"cand_{ci}") for ci in extra]

    # sync model: piecewise carries it (global of a sign-flipping schedule is ~0)
    g_c = data.get("global_offset_ms")
    gcred = ramp_ms(g_c - ref["global_offset_ms"]) if is_num(g_c) else 0.0
    creds = []
    for seg in ref["piecewise_offsets"]:
        mid = 0.5 * (seg["start_sec"] + seg["end_sec"])
        got = offset_at(data.get("piecewise_offsets"), mid, data.get("global_offset_ms"))
        # strict: sign matters (the instruction defines correction_ms = visible-audio)
        creds.append(ramp_ms(got - seg["offset_ms"]) if got is not None else 0.0)
    pcred = sum(creds) / len(creds) if creds else 0.0
    sync = 0.10 * gcred + 0.90 * pcred

    bd["event_detection_score"] = round(event_detection, 4)
    bd["timing_score"] = round(timing, 4)
    bd["sync_model_score"] = round(sync, 4)
    bd["recall"] = round(R, 3); bd["precision"] = round(P, 3)

    json_part = W_EVENT * event_detection + W_TIMING * timing + W_SYNC * sync + W_SCHEMA * bd["schema_score"]
    if media is None:
        reward = json_part / (W_EVENT + W_TIMING + W_SYNC + W_SCHEMA)  # no mp4 -> renormalise
    else:
        reward = json_part + W_MEDIA * media
    bd["reward"] = round(max(0.0, min(1.0, reward)), 4)
    finish(bd)


if __name__ == "__main__":
    main()
