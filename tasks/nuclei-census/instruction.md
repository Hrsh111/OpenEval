# Nuclei census — segment and quantify a histology slide

You are given **10 hematoxylin-stained (H&E) histopathology fields** at:

`/app/data/fields/field_01.png … field_10.png`

`/app/data/fields/manifest.json` lists each field's pixel dimensions and the area
bins used for the size report. The fields are real tissue micrographs: the purple
objects are cell **nuclei**, densely packed and frequently touching or overlapping,
on a paler cytoplasm/stroma background.

Your job is to run a two-stage image-analysis pipeline on every field:

1. **Segmentation** — delineate the individual nuclei (e.g. with an image library
   such as OpenCV or scikit-image: stain/colour separation, thresholding, distance
   transform + watershed, etc.). Touching nuclei must be split into separate objects.
2. **Morphometry** — for every nucleus you found, measure its **centroid** (x, y in
   pixels, origin top-left) and its **area** (number of pixels it covers), e.g. with
   `skimage.measure.regionprops` / `cv2` contours and your own tabulation.

## Deliverable

**`/app/output/cells.json`** — one list of nuclei per field:

```json
{
  "field_01": [ {"x": 123.4, "y": 45.6, "area": 318}, {"x": 200.1, "y": 88.0, "area": 274}, ... ],
  "field_02": [ ... ],
  ...
  "field_10": [ ... ]
}
```

`x` is the column and `y` is the row of the nucleus centroid (pixels, top-left origin);
`area` is the nucleus area in pixels. List every nucleus you detect, once each.

**Format requirements** (a misformatted answer scores 0):
- Each entry must be a JSON **object** with numeric keys `x`, `y`, `area` — not an
  array like `[x, y, area]`.
- Use exactly the field ids `field_01` … `field_10` (two-digit, zero-padded — the same
  strings as the input filenames). A field you omit scores 0 for that field.
- `manifest.json` reports each field's `dims` as `[height, width]` (rows, columns), and
  `area_bins` as the size-histogram edges used below.

## How it is scored (deterministic, per field, then averaged)

- **Detection F1.** Each centroid you report is matched, greedily and one-to-one, to the
  nearest true-nucleus **centroid within 5 pixels** (Euclidean distance). A matched
  prediction is a true positive; a prediction with no true centroid within 5 px is a
  false positive; every true nucleus left unmatched is a false negative.
  `F1 = 2·TP / (2·TP + FP + FN)`. So each centroid must be placed close to a real
  nucleus **centre** — one centroid sitting between two merged nuclei matches neither,
  and two centroids on one nucleus give one TP and one FP.
- **Size fidelity.** The distribution of your reported areas is compared to the true
  area histogram over fixed bins (`manifest.json → area_bins`):
  `size_score = 1 − ½·total_variation(your_hist, true_hist)`.
- `field_score = F1 · (0.7 + 0.3·size_score)`; the final score is the mean over the
  10 fields. So you must both **find the right nuclei** (under-merging touching
  clumps or over-splitting both hurt) and **measure their sizes** correctly.

## Notes

- Counts and centroids come from expert per-nucleus annotations; a careful human can
  separate these nuclei by eye. The difficulty is doing it from pixels alone.
- **Do not use the internet.** Everything you need is under `/app/data/`. No
  pretrained segmentation model is provided; use classical image analysis.
- Report centroids in pixel coordinates of each field's own image (top-left origin).
