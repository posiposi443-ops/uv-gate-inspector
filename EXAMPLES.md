# Examples

Nine reproducible cases, generated and scored entirely by `examples/make_gallery.py`:

```bash
blender -b --python examples/make_gallery.py
```

Each case shows the checker render, the UV layout, the score, and which gates tripped.

## Default cube — score 83/100

<img src="docs/examples/cube_default_checker.png" width="320"> <img src="docs/examples/cube_default_layout.png" width="320">

- FAIL: UV space fill / WARN: none
- islands 1, angle 0.0°, area 0.0 log2, overlap 0.0%, texel CV 0.0, visible seams 0.0%, fill 37.4%
- Blender's default cube UV: clean cross layout, decent baseline.

## Cylinder, textbook seams — score 92/100

<img src="docs/examples/cylinder_seamed_checker.png" width="320"> <img src="docs/examples/cylinder_seamed_layout.png" width="320">

- FAIL: none / WARN: UV space fill
- islands 3, angle 0.0°, area 0.0 log2, overlap 0.0%, texel CV 0.0, visible seams 13.7%, fill 47.6%
- Textbook cylinder: cap seams + one vertical cut. Near-perfect.

## Cylinder, no seams — score 83/100

<img src="docs/examples/cylinder_no_seam_checker.png" width="320"> <img src="docs/examples/cylinder_no_seam_layout.png" width="320">

- FAIL: Visible seams / WARN: none
- islands 34, angle 0.0°, area 0.0 log2, overlap 0.0%, texel CV 0.0, visible seams 83.6%, fill 71.4%
- Same cylinder, no seams at all: the unwrap collapses onto itself.
- Note: it does not collapse — the unwrapper silently cuts it into 34 islands for you (with 2 flipped faces). "No seams" means "someone else picks your seams".

## Sphere, single meridian seam — score 50/100

<img src="docs/examples/sphere_seamed_checker.png" width="320"> <img src="docs/examples/sphere_seamed_layout.png" width="320">

- FAIL: Distortion (area), Visible seams / WARN: Distortion (angle), UV space fill
- islands 1, angle 5.627°, area 1.8634 log2, overlap 0.0%, texel CV 0.0, visible seams 100.0%, fill 51.6%
- Sphere with a single meridian seam: poles pay the price in area.
- The classic butterfly layout: the poles pay for the single seam with heavy area compression.

## Sphere, Smart UV Project — score 58/100

<img src="docs/examples/sphere_smart_checker.png" width="320"> <img src="docs/examples/sphere_smart_layout.png" width="320">

- FAIL: Visible seams / WARN: Distortion (angle), Distortion (area), UV space fill
- islands 6, angle 6.59°, area 0.1624 log2, overlap 0.0%, texel CV 0.0, visible seams 100.0%, fill 52.1%
- Sphere via Smart UV Project: low distortion, but shattered islands.

## Suzanne, Smart UV Project — score 75/100

<img src="docs/examples/suzanne_smart_checker.png" width="320"> <img src="docs/examples/suzanne_smart_layout.png" width="320">

- FAIL: none / WARN: Distortion (angle), Overlap, Visible seams
- islands 100, angle 7.262°, area 0.1427 log2, overlap 0.107%, texel CV 0.0081, visible seams 33.3%, fill 61.1%
- Organic shape via Smart UV: the one-click result on a real head.

## Scaled after unwrap — score 67/100

<img src="docs/examples/scaled_after_unwrap_checker.png" width="320"> <img src="docs/examples/scaled_after_unwrap_layout.png" width="320">

- FAIL: Distortion (area), UV space fill / WARN: none
- islands 1, angle 0.0°, area 1.1711 log2, overlap 0.0%, texel CV 0.0, visible seams 0.0%, fill 37.4%
- Cube stretched AFTER unwrapping: silent area distortion. Very common.
- The geometry changed but the UVs did not. Nothing looks wrong in the viewport until you texture it.

## Mirrored shells, stacked UVs — score 83/100

<img src="docs/examples/mirrored_overlap_checker.png" width="320"> <img src="docs/examples/mirrored_overlap_layout.png" width="320">

- FAIL: Overlap / WARN: none
- islands 2, angle 0.0°, area 0.0 log2, overlap 100.0%, texel CV 0.0, visible seams 0.0%, fill 81.1%
- Mirrored shells stacked on the same UVs: 100% overlap. Fine for tiling textures, fatal for baking.
- 100% overlap is intentional and fine for tiling materials — and exactly what breaks baking. The gate cannot know your intent; you do.

## UVs outside the 0-1 tile — score 83/100

<img src="docs/examples/uv_outside_checker.png" width="320"> <img src="docs/examples/uv_outside_layout.png" width="320">

- FAIL: UV space fill / WARN: none
- islands 1, angle 0.0°, area 0.0 log2, overlap 0.0%, texel CV 0.0, visible seams 0.0%, fill 16.0%
- UVs pushed outside the 0-1 tile: fill collapses, bounds tell you why.

## How to read the score

Lower is more broken, but a mid score is not automatically safe: the per-gate
FAIL list is the real output, the score is only a summary. A shattered unwrap
can pass most gates while being unpaintable — check the island count too.
