# Occlusion Depth Ordering

You are given 12 flat image panels in `/app/data/panels/` (`panel_01.png` …
`panel_12.png`). Each panel shows several **overlapping blobs** that all share the
**same flat grey fill** and a thin dark outline, and each blob is tagged with a
capital letter. The blobs were drawn in a fixed front-to-back stacking order
(some are on top of others).

`/app/data/panels.json` lists, for each panel, the letters of the blobs it
contains (unordered) — so you do not need to read the letters off the image.

## Your task

For every panel, determine the **front-to-back depth order** of its blobs — i.e.
which blob is on top, which is under it, and so on.

## Deliverable

Write the result to `/app/output/answer.json`:

```json
{
  "panel_01": ["B", "D", "A", "C"],
  "panel_02": ["A", "C", "E", "B", "D"]
}
```

The list for each panel is the letters ordered **front (on top) → back (behind)**.

## How to read the stacking

Because all blobs share the same fill, the only cue to depth is the **outlines**:
where two blobs overlap, the blob that is **in front** has a continuous outline
through the overlap, while the blob **behind** has its outline hidden (interrupted)
under the front blob. There is no image-viewing tool — analyse the panels with
code (Pillow, numpy, scipy, and OpenCV are installed).

## Scoring

For each pair of blobs that actually overlap, your answer is correct on that pair
if it puts the right blob in front. The score is your overall pairwise accuracy
across all overlapping pairs, renormalised so a random guess scores ~0 and the
fully correct ordering scores 1.0. Only overlapping pairs are scored (a pair that
does not overlap has no determinable order).
