You are given a short audio-video clip at:

`/app/data/source.mp4`

The clip is a montage of real physical test events (water-impact splashes, a
structural crash, a mechanical drop). **Its audio track is misaligned with the
video**: the event sounds do not play at the moment the events are visible. Your
job is to recover the event timing and describe how to correct the audio.

## Deliverable

**`/app/output/sync_events.json`** — the analysis, graded in detail:

```json
{
  "events": [
    { "id": "event_01", "label": "impact", "visible_time_sec": 1.42,
      "audio_time_sec": 2.08, "correction_ms": -660 }
  ],
  "global_offset_ms": -660,
  "piecewise_offsets": [ { "start_sec": 0.0, "end_sec": 5.0, "offset_ms": -660 } ],
  "summary": "Audio was ~660 ms late; advanced it to match the picture."
}
```

Required per event: `id`, `label`, `visible_time_sec` (when the event is visible),
`audio_time_sec` (when its sound occurs in the **original** `source.mp4`), and
`correction_ms` = ms to shift that event's audio to match the picture =
`(visible_time_sec - audio_time_sec) * 1000` (negative = audio late, advance it;
positive = audio early, delay it). `global_offset_ms`, `piecewise_offsets` and
`summary` describe the overall correction. Use only these labels: `impact`,
`horn`, `machine_pulse`, `splash`, `ignition`, `door_slam`, `unknown_event`.

## Notes

- The video alone does not tell you the audio offset, and the audio alone does not
  tell you when events are visible — you must align the two.
- **The offset is not constant and can change direction.** In some parts the audio
  is *late* (after the picture); in others it is *early* (before the picture). Do
  not assume a single global shift.
- **Some sounds have no visible cause.** Those are not events — ignore them.
- Estimate the timing; frame-perfect is not required (within ~100 ms gets full
  credit, with partial credit further out).
- You **may optionally** also write a repaired `/app/output/output.mp4` (same
  video, audio realigned to it) for a small sanity bonus, but it is not required
  and the JSON dominates the score.
- **Do not use the internet.** Everything you need is in `/app/data/`.
