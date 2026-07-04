# About `source.mp4`

`source.mp4` (in `/app/data/`) is a short (~14 s) montage built from real
public-domain physical test footage. It contains a handful of distinct, clearly
visible physical events — water-impact splashes, a structural crash, and a
mechanical drop — each with a matching sound on the audio track.

**The audio is deliberately out of sync with the video.** Each event's sound plays
at the wrong time relative to the moment the event is visible, and the amount and
*direction* of the shift is not the same across the whole clip.

Your task is to **analyse the timing**: for each visible event work out when it is
visible, when its sound occurs, and how far the audio must shift to line up, and
write the analysis to `/app/output/sync_events.json` (the primary, graded
deliverable). You *may* optionally also write a repaired `/app/output/output.mp4`
for a small bonus, but it is not required. See the task instructions for the exact
deliverables.

Tips (no answers here):

- The visible events are the obvious physical moments on screen (the splash
  erupting, the crash, the mechanical drop). The event sounds are sharp onsets in
  the audio waveform.
- `ffmpeg` / `ffprobe`, `numpy`, `scipy` and `opencv` are installed; you can detect
  audio onsets and the matching visible moments and measure the gap between them.
  If you choose to also produce the optional repaired clip, you can split the audio
  into segments, re-time them, and mux them back with the unchanged video.
- A few sounds in the clip have no visible cause — those are not events.
- Work entirely offline. Do not use the internet.

This file and `SOURCES.md` contain no timing answers.
