# Examples

Nine reproducible cases, generated and scored entirely by `examples/make_gallery.py`:

```bash
blender -b --python examples/make_gallery.py
```

Each case shows the checker render, the UV layout, the score, and which gates tripped.

## Default cube — score 93/100 (bake profile)

<img src="docs/examples/cube_default_checker.png" width="320"> <img src="docs/examples/cube_default_layout.png" width="320">

- By profile: bake **93** / handpaint **95** / tiling **100** / lightmap **89**
- FAIL: none / WARN: UV space fill
- islands 1 (shells 1), angle 0.0°, area 0.0 log2, overlap 0.0%, texel CV 0.0, visible seams 0.0%, fill 37.4%, flipped 0, outside 0-1: 0.0%
- Blender's default cube UV: clean cross layout, decent baseline.

## Cylinder, textbook seams — score 95/100 (bake profile)

<img src="docs/examples/cylinder_seamed_checker.png" width="320"> <img src="docs/examples/cylinder_seamed_layout.png" width="320">

- By profile: bake **95** / handpaint **96** / tiling **99** / lightmap **94**
- FAIL: none / WARN: UV space fill
- islands 3 (shells 1), angle 0.0°, area 0.0 log2, overlap 0.0%, texel CV 0.0, visible seams 13.7%, fill 47.6%, flipped 0, outside 0-1: 0.0%
- Textbook cylinder: cap seams + one vertical cut. Near-perfect.

## Cylinder, no seams — score 40/100 (bake profile)

<img src="docs/examples/cylinder_no_seam_checker.png" width="320"> <img src="docs/examples/cylinder_no_seam_layout.png" width="320">

- **Score capped by: fragmentation**
- By profile: bake **40** / handpaint **40** / tiling **67** / lightmap **90**
- FAIL: Visible seams, Fragmentation, Flipped faces / WARN: none
- islands 34 (shells 1), angle 0.0°, area 0.0 log2, overlap 0.0%, texel CV 0.0, visible seams 83.6%, fill 71.4%, flipped 2, outside 0-1: 0.0%
- Same cylinder, no seams at all: the unwrap collapses onto itself.
- Note: it does not collapse — the unwrapper silently cuts it into 34 islands for you (with 2 flipped faces). "No seams" means "someone else picks your seams".

## Sphere, single meridian seam — score 65/100 (bake profile)

<img src="docs/examples/sphere_seamed_checker.png" width="320"> <img src="docs/examples/sphere_seamed_layout.png" width="320">

- **Score capped by: area distortion**
- By profile: bake **65** / handpaint **72** / tiling **59** / lightmap **82**
- FAIL: Distortion (area), Visible seams / WARN: none
- islands 1 (shells 1), angle 5.627°, area 1.8634 log2, overlap 0.0%, texel CV 0.0, visible seams 100.0%, fill 51.6%, flipped 0, outside 0-1: 0.0%
- Sphere with a single meridian seam: poles pay the price in area.
- The classic butterfly layout: the poles pay for the single seam with heavy area compression.

## Sphere, Smart UV Project — score 87/100 (bake profile)

<img src="docs/examples/sphere_smart_checker.png" width="320"> <img src="docs/examples/sphere_smart_layout.png" width="320">

- By profile: bake **87** / handpaint **82** / tiling **77** / lightmap **92**
- FAIL: Visible seams / WARN: none
- islands 6 (shells 1), angle 6.59°, area 0.1624 log2, overlap 0.0%, texel CV 0.0, visible seams 100.0%, fill 52.1%, flipped 0, outside 0-1: 0.0%
- Sphere via Smart UV Project: low distortion, but shattered islands.
- Six large clean islands — an honestly decent automatic result on a sphere.

## Suzanne, Smart UV Project — score 40/100 (bake profile)

<img src="docs/examples/suzanne_smart_checker.png" width="320"> <img src="docs/examples/suzanne_smart_layout.png" width="320">

- **Score capped by: fragmentation**
- By profile: bake **40** / handpaint **40** / tiling **79** / lightmap **96**
- FAIL: Fragmentation / WARN: none
- islands 100 (shells 3), angle 7.262°, area 0.1427 log2, overlap 0.107%, texel CV 0.0081, visible seams 33.3%, fill 61.1%, flipped 0, outside 0-1: 0.0%
- Organic shape via Smart UV: the one-click result on a real head.
- 100 islands on a 500-face head. Low distortion per island, unpaintable as a whole — the fragmentation gate is what catches this.

## Scaled after unwrap — score 65/100 (bake profile)

<img src="docs/examples/scaled_after_unwrap_checker.png" width="320"> <img src="docs/examples/scaled_after_unwrap_layout.png" width="320">

- **Score capped by: area distortion**
- By profile: bake **65** / handpaint **84** / tiling **65** / lightmap **77**
- FAIL: Distortion (area) / WARN: UV space fill
- islands 1 (shells 1), angle 0.0°, area 1.1711 log2, overlap 0.0%, texel CV 0.0, visible seams 0.0%, fill 37.4%, flipped 0, outside 0-1: 0.0%
- Cube stretched AFTER unwrapping: silent area distortion. Very common.
- The geometry changed but the UVs did not. Nothing looks wrong in the viewport until you texture it.

## Mirrored shells, stacked UVs — score 15/100 (bake profile)

<img src="docs/examples/mirrored_overlap_checker.png" width="320"> <img src="docs/examples/mirrored_overlap_layout.png" width="320">

- **Score capped by: overlap**
- By profile: bake **15** / handpaint **15** / tiling **100** / lightmap **10**
- FAIL: Overlap / WARN: none
- islands 2 (shells 2), angle 0.0°, area 0.0 log2, overlap 100.0%, texel CV 0.0, visible seams 0.0%, fill 81.1%, flipped 0, outside 0-1: 0.0%
- Mirrored shells stacked on the same UVs: 100% overlap. Fine for tiling textures, fatal for baking.
- 100% overlap is intentional and fine for tiling textures — and exactly what breaks baking. The gate cannot know your intent; you do.

## UVs outside the 0-1 tile — score 40/100 (bake profile)

<img src="docs/examples/uv_outside_checker.png" width="320"> <img src="docs/examples/uv_outside_layout.png" width="320">

- **Score capped by: poor fill, UVs outside 0-1**
- By profile: bake **40** / handpaint **40** / tiling **100** / lightmap **30**
- FAIL: UV space fill / WARN: none
- islands 1 (shells 1), angle 0.0°, area 0.0 log2, overlap 0.0%, texel CV 0.0, visible seams 0.0%, fill 16.0%, flipped 0, outside 0-1: 57.33%
- UVs pushed outside the 0-1 tile: fill collapses, bounds tell you why.

## How to read the score

Per-gate qualities are continuous curves (no cliff to game by 0.01), combined
as a weighted sum, then **fatal defects cap the total** — overlap above 2%
caps the score at 40 no matter how pretty the packing is, the way a reviewer
rejects a layout outright. Every triggered cap is reported. The per-gate list
and the caps are the real output; the score is only a summary.

**The same layout scores differently per profile, on purpose.** Stacked
mirrored UVs are fatal for `bake` and fine for `tiling`; an atomized
layout is unpaintable for `handpaint` and normal for `lightmap`. Pick the
profile that matches what the UVs are for.
