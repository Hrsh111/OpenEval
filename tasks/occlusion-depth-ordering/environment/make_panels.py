#!/usr/bin/env python3
"""Build-time generator for occlusion-depth-ordering (NOT shipped to the solver).

Each panel is a flat anti-aliased raster of K heavily-overlapping, irregular
blobs that ALL share the same flat grey fill and a thin dark outline, drawn in a
fixed back-to-front z-order, each tagged with a letter. The only cue to the depth
order is OUTLINE OCCLUSION: where two blobs overlap, the FRONT blob's outline is
continuous and the BACK blob's outline is hidden. A human reads this instantly;
code cannot segment the blobs (same fill => the grey region is one connected
component; flood-fill leaks across the broken outlines).

Outputs:
    <out>/panels/panel_NN.png           solver-visible flat rasters
    <out>/panels.json                   solver-visible: {panel: [letters...]} (unordered)
    <out>/ground_truth.json             verifier-only: front-to-back order + overlapping pairs
"""
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SS = 2                       # supersample for anti-aliasing
W = 460
LETTERS = "ABCDEFGH"
GREY = (214, 214, 214)
OUTLINE = (40, 40, 40)
BG = (255, 255, 255)

# panel configs: (n_blobs,) -- 12 panels, K from 4..6
PANELS = [4, 5, 5, 6, 4, 6, 5, 6, 5, 4, 6, 5]


def _rng(seed):
    import random
    return random.Random(seed)


def blob_polygon(rng, cx, cy, r):
    n = rng.randint(16, 22)
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        rr = r * rng.uniform(0.72, 1.18)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def font(sz):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
        try:
            return ImageFont.truetype(p, sz)
        except Exception:
            continue
    return ImageFont.load_default()


def make_panel(seed, k):
    rng = _rng(seed)
    S = W * SS
    cx0, cy0 = S / 2, S / 2
    # centroids on a small jittered ring so blobs overlap heavily
    ring = S * 0.16
    cents = []
    for i in range(k):
        a = 2 * math.pi * i / k + rng.uniform(-0.4, 0.4)
        cents.append((cx0 + ring * math.cos(a) + rng.uniform(-S * 0.04, S * 0.04),
                      cy0 + ring * math.sin(a) + rng.uniform(-S * 0.04, S * 0.04)))
    radii = [S * rng.uniform(0.20, 0.26) for _ in range(k)]
    polys = [blob_polygon(rng, cents[i][0], cents[i][1], radii[i]) for i in range(k)]
    letters = list(LETTERS[:k])

    # draw order = z-order back..front (a random permutation of blob indices)
    order = list(range(k))
    rng.shuffle(order)                       # order[0] is back-most, order[-1] front-most

    img = Image.new("RGB", (S, S), BG)
    d = ImageDraw.Draw(img)
    for idx in order:                        # back -> front
        d.polygon(polys[idx], fill=GREY)
        d.line(polys[idx] + [polys[idx][0]], fill=OUTLINE, width=3 * SS)
    # letters on top, at centroids
    f = font(int(34 * SS))
    for i in range(k):
        tx, ty = cents[i]
        bb = d.textbbox((0, 0), letters[i], font=f)
        d.text((tx - (bb[2] - bb[0]) / 2, ty - (bb[3] - bb[1]) / 2 - bb[1]),
               letters[i], fill=(20, 20, 20), font=f)
    img = img.resize((W, W), Image.Resampling.LANCZOS)

    # overlapping pairs (mask intersection on the full-res polygons)
    masks = []
    for i in range(k):
        m = Image.new("L", (S, S), 0)
        ImageDraw.Draw(m).polygon(polys[i], fill=255)
        masks.append(m)
    import numpy as np
    arrs = [np.asarray(m) > 0 for m in masks]
    overlaps = []
    for i in range(k):
        for j in range(i + 1, k):
            inter = int((arrs[i] & arrs[j]).sum())
            if inter > (S * S) * 0.004:       # meaningful overlap only
                overlaps.append([letters[i], letters[j]])

    front_to_back = [letters[idx] for idx in reversed(order)]
    return img, letters, front_to_back, overlaps


def main():
    out = Path(sys.argv[1])
    (out / "panels").mkdir(parents=True, exist_ok=True)
    panels_json = {}
    gt = {}
    for n, k in enumerate(PANELS, 1):
        img, letters, ftb, overlaps = make_panel(1000 + n * 7, k)
        name = f"panel_{n:02d}"
        img.save(out / "panels" / f"{name}.png")
        panels_json[name] = letters           # unordered list of letters present
        gt[name] = {"front_to_back": ftb, "overlapping_pairs": overlaps}
    (out / "panels.json").write_text(json.dumps(panels_json, indent=2))
    (out / "ground_truth.json").write_text(json.dumps(gt, indent=2))
    npairs = sum(len(v["overlapping_pairs"]) for v in gt.values())
    print(f"wrote {len(PANELS)} panels, {npairs} scored overlapping pairs")


if __name__ == "__main__":
    main()
