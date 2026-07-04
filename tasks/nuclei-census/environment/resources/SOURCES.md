# Sources

## Imagery + Ground Truth

- **2018 Data Science Bowl nuclei dataset**, redistributed by the Broad Institute as
  **BBBC038** (Broad Bioimage Benchmark Collection).
  - URL: https://bbbc.broadinstitute.org/BBBC038
  - License: **Creative Commons CC0 1.0** (public-domain dedication).
- The 10 fields shipped here are real **hematoxylin & eosin (H&E)** histopathology
  images from the `stage1_train` split, each with expert **per-nucleus instance
  masks**. From the 97 H&E fields, the 10 with the lowest classical-watershed
  detection F1 and 45-130 nuclei were selected.
- Each selected image was copied under a generic name (`field_01.png` ...
  `field_10.png`); the original dataset hash was removed so per-image counts cannot
  be looked up from the filenames.

## Derived Files

- `environment/resources/fields/field_XX.png` - solver-visible RGB micrographs.
- `environment/resources/fields/manifest.json` - per-field dimensions and the area
  bins used by the size-distribution score.
- `tests/reference/ground_truth.json` - verifier-only authoritative ground truth:
  per-field nucleus count, per-nucleus centroid and area, and true area histogram.
- `tests/reference/field_XX_labels.png` - verifier-only 16-bit instance-label maps
  used for provenance. These render near-black in ordinary viewers because label
  values are small integers in a 16-bit image; the labels are intact.
- `tests/reference/field_XX_gt.png` - verifier-only, human-viewable QA overlays that
  color each ground-truth nucleus over the real field.

All counts, centroids, and areas are derived directly from expert per-nucleus masks.
No third-party fonts or other assets are used.
