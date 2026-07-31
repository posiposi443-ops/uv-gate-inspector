# UV Gate Inspector

A small Blender add-on that scores UV maps against **eight numeric quality
gates** — like a linter for UVs. One click gives you a per-gate verdict and an
aggregate 0–100 score, judged for the workflow you pick (bake / hand painting /
tiling / lightmap). No AI, no network, no dependencies beyond Blender itself.

I built it because checking UVs by rotating a checker texture and squinting is
tedious. The measuring instruments all exist (stretch overlays, texel density
tools, overlap selection) — this add-on just bundles them into one verdict you
can also run headless, so your UVs can be *tested* instead of *eyeballed*.

## Gates

| Gate | What it measures | Full quality | Zero quality | Weight |
|---|---|---|---|---|
| Distortion (angle) | mean \|3D angle − UV angle\| per corner | ≤ 2° | ≥ 25° | 0.16 |
| Distortion (area) | mean \|log2(UV share / 3D share)\| per face | ≤ 0.05 | ≥ 1.2 | 0.16 |
| Overlap | double-covered UV pixels / covered pixels | ≤ 0.05% | ≥ 8% | 0.16 |
| Texel density CV | density variation across islands | ≤ 0.08 | ≥ 0.8 | 0.09 |
| Visible seams | seam length not hidden by creases/concavity | ≤ 20% | ≥ 110% | 0.07 |
| UV space fill | covered fraction of the 0–1 tile | ≥ 60% | ≤ 20% | 0.12 |
| Fragmentation | (islands − shells) / √faces | ≤ 0.2 | ≥ 2.5 | 0.16 |
| Flipped faces | UV-mirrored faces | ≤ 0.1% | ≥ 3% | 0.08 |

Each metric maps to a continuous 0–1 quality (no cliff to game by 0.01), the
score is the weighted sum, and then **fatal defects cap the total**: overlap
> 2% caps at 40 (> 15% at 15), flipped > 1% at 40, heavy distortion at 65/25,
fragmentation at 55/40, UVs outside 0–1 at 40 — the way a reviewer rejects an
otherwise pretty layout. Every triggered cap is reported next to the score.
The scoring was calibrated against 18 measured cases (three real production
subjects × three unwrap strategies, plus the gallery below) until the ranking
matched human judgment on all of them.

Also reported: island count, shell count, mean texel density, UV bounds.

## Profiles

UV quality is relative to what the UVs are for. Stacked mirrored UVs are a
standard trick for symmetric game characters and fatal for baking; tiling
architecture UVs live outside 0-1 by design; lightmap UVs are legitimately
atomized. So the judge takes a profile:

| Profile | Judged for | Key differences |
|---|---|---|
| `bake` (default) | unique texturing + baking | overlap, flips, out-of-tile UVs are fatal |
| `handpaint` | manual texture painting | fragmentation and visible seams weigh most |
| `tiling` | repeating materials | overlap, fill and out-of-tile UVs are ignored |
| `lightmap` | lightmap UV1 | atomization is fine; overlap fatal above 0.5% |

The same layout scores differently per profile, on purpose — a stacked-mirror
layout is 15/100 for `bake` and 100/100 for `tiling`. Pick the profile in the
panel dropdown, or pass it as the third argument to `examples/check_uv.py`.

**[See EXAMPLES.md](EXAMPLES.md)** for nine reproducible cases — good cylinders,
shattered spheres, stacked mirrored UVs, meshes scaled after unwrapping — each
with its checker render, UV layout, and the gates it trips.

**Honest caveat:** the *visible seams* gate is a geometric proxy (creases and
concave valleys count as hidden). It has no notion of viewpoint, so treat it as
a hint. On organic meshes it can rank a shattered auto-unwrap above a clean
artist-style layout — the other five gates are the reliable ones.

## Use it three ways

**GUI** — install the zip, press N in the 3D View, open the *UV Gates* tab,
click *Inspect UV*. Export the result as JSON with one more click.

**Headless / CI** — score every mesh in a .blend and get a proper exit code:

```bash
blender -b scene.blend --python examples/check_uv.py -- report.json 60
# exit 0 if every mesh scores >= 60, exit 1 otherwise
```

**From scripts / MCP** — `gates_core.py` is a plain module with two functions,
`measure(mesh)` and `evaluate(metrics)`. Import it from anything that can reach
`bpy`, including a live Blender session driven over MCP.

## Install

Download the release zip, then in Blender:
*Edit > Preferences > Add-ons > Install from Disk* and enable *UV Gate Inspector*.
Requires Blender 4.2+.

## 日本語

UVの歪み(角度/面積)・重なり・テクセル密度ムラ・シーム可視性・充填率・
断片化・反転面を8つの数値ゲートで採点するアドオンです。各指標は連続カーブで
0〜1の品質値になり、加重合成後に致命傷(重なり>2%等)がスコアを頭打ちに
します(かかったキャップは明示されます)。UVの良し悪しは用途相対なので、
採点プロファイル(bake/handpaint/tiling/lightmap)を選べます —
ミラー重ねUVはbakeでは15点、tilingでは100点になります。チェッカーを貼って
目視で回す作業を、ボタン一つの採点に置き換えます。ヘッドレス実行
(`examples/check_uv.py`)にも対応し、FAILで非ゼロ終了コードを返すので
CIに組み込めます。LLM・ネットワークは不要の純機械チェックです。
シーム可視性ゲートのみ幾何近似(視点非依存)のため参考値です。

## License

GPL-3.0-or-later (as required for Blender add-ons).

![Panel](docs/panel.png)
