# UV Gate Inspector

A small Blender add-on that scores UV maps against **six numeric quality gates** —
like a linter for UVs. One click gives you PASS / WARN / FAIL per gate and an
aggregate 0–100 score. No AI, no network, no dependencies beyond Blender itself.

I built it because checking UVs by rotating a checker texture and squinting is
tedious. The measuring instruments all exist (stretch overlays, texel density
tools, overlap selection) — this add-on just bundles them into one verdict you
can also run headless, so your UVs can be *tested* instead of *eyeballed*.

## Gates

| Gate | What it measures | PASS | WARN |
|---|---|---|---|
| Distortion (angle) | mean |3D angle − UV angle| per corner | ≤ 4° | ≤ 10° |
| Distortion (area) | mean \|log2(UV share / 3D share)\| per face | ≤ 0.15 | ≤ 0.50 |
| Overlap | double-covered UV pixels / covered pixels | ≤ 0.1% | ≤ 1% |
| Texel density CV | density variation across islands | ≤ 0.15 | ≤ 0.35 |
| Visible seams | seam length not hidden by creases/concavity | ≤ 30% | ≤ 60% |
| UV space fill | covered fraction of the 0–1 tile | ≥ 60% | ≥ 40% |

Also reported: island count, flipped faces, mean texel density, UV bounds.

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

UVの歪み(角度/面積)・重なり・テクセル密度ムラ・シーム可視性・充填率を
6つの数値ゲートで採点するアドオンです。チェッカーテクスチャを貼って目視で
回す作業を、ボタン一つのPASS/WARN/FAILに置き換えます。ヘッドレス実行
(`examples/check_uv.py`)にも対応し、FAILで非ゼロ終了コードを返すので
CIに組み込めます。LLM・ネットワークは不要の純機械チェックです。
シーム可視性ゲートのみ幾何近似(視点非依存)のため参考値です。

## License

GPL-3.0-or-later (as required for Blender add-ons).

![Panel](docs/panel.png)
