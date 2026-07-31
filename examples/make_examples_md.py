# SPDX-License-Identifier: GPL-3.0-or-later
# Regenerate EXAMPLES.md from docs/examples/gallery.json (run make_gallery.py first).
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rows = json.load(open(os.path.join(ROOT, "docs", "examples", "gallery.json")))

NAME = {
    "cube_default": "Default cube",
    "cylinder_seamed": "Cylinder, textbook seams",
    "cylinder_no_seam": "Cylinder, no seams",
    "sphere_seamed": "Sphere, single meridian seam",
    "sphere_smart": "Sphere, Smart UV Project",
    "suzanne_smart": "Suzanne, Smart UV Project",
    "scaled_after_unwrap": "Scaled after unwrap",
    "mirrored_overlap": "Mirrored shells, stacked UVs",
    "uv_outside": "UVs outside the 0-1 tile",
}
EXTRA = {
    "cylinder_no_seam": "Note: it does not collapse — the unwrapper silently cuts it into 34 islands for you (with 2 flipped faces). \"No seams\" means \"someone else picks your seams\".",
    "sphere_seamed": "The classic butterfly layout: the poles pay for the single seam with heavy area compression.",
    "sphere_smart": "Six large clean islands — an honestly decent automatic result on a sphere.",
    "suzanne_smart": "100 islands on a 500-face head. Low distortion per island, unpaintable as a whole — the fragmentation gate is what catches this.",
    "scaled_after_unwrap": "The geometry changed but the UVs did not. Nothing looks wrong in the viewport until you texture it.",
    "mirrored_overlap": "100% overlap is intentional and fine for tiling textures — and exactly what breaks baking. The gate cannot know your intent; you do.",
}

out = [
    "# Examples", "",
    "Nine reproducible cases, generated and scored entirely by `examples/make_gallery.py`:",
    "", "```bash", "blender -b --python examples/make_gallery.py", "```", "",
    "Each case shows the checker render, the UV layout, the score, and which gates tripped.", "",
]
for c in rows:
    n = c["case"]
    fails = [g["label"] for g in c["gates"] if g["status"] == "FAIL"]
    warns = [g["label"] for g in c["gates"] if g["status"] == "WARN"]
    m = c["metrics"]
    p = c.get("profiles", {})
    out += [f"## {NAME[n]} — score {c['score']}/100 (bake profile)", ""]
    out += [f'<img src="docs/examples/{n}_checker.png" width="320"> <img src="docs/examples/{n}_layout.png" width="320">', ""]
    if c.get("caps"):
        out += [f"- **Score capped by: {', '.join(c['caps'])}**"]
    if p:
        out += ["- By profile: " + " / ".join(f"{k} **{v}**" for k, v in p.items())]
    out += [f"- FAIL: {', '.join(fails) if fails else 'none'} / WARN: {', '.join(warns) if warns else 'none'}"]
    out += [f"- islands {m['islands']} (shells {m['shells']}), angle {m['angle_dist_deg']}°, "
            f"area {m['area_dist_log2']} log2, overlap {m['overlap_pct']}%, texel CV {m['texel_cv']}, "
            f"visible seams {m['seam_visible_pct']}%, fill {m['fill_pct']}%, "
            f"flipped {m['flipped_faces']}, outside 0-1: {m['uv_outside_pct']}%"]
    out += [f"- {c['lesson']}"]
    if n in EXTRA:
        out += [f"- {EXTRA[n]}"]
    out += [""]
out += [
    "## How to read the score", "",
    "Per-gate qualities are continuous curves (no cliff to game by 0.01), combined",
    "as a weighted sum, then **fatal defects cap the total** — overlap above 2%",
    "caps the score at 40 no matter how pretty the packing is, the way a reviewer",
    "rejects a layout outright. Every triggered cap is reported. The per-gate list",
    "and the caps are the real output; the score is only a summary.", "",
    "**The same layout scores differently per profile, on purpose.** Stacked",
    "mirrored UVs are fatal for `bake` and fine for `tiling`; an atomized",
    "layout is unpaintable for `handpaint` and normal for `lightmap`. Pick the",
    "profile that matches what the UVs are for.", "",
]
open(os.path.join(ROOT, "EXAMPLES.md"), "w").write("\n".join(out))
print("EXAMPLES.md written,", len(rows), "cases")
