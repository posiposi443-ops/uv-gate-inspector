# SPDX-License-Identifier: GPL-3.0-or-later
# Headless CI check: score every UV-mapped mesh in a .blend, exit non-zero on FAIL.
#
#   blender -b scene.blend --python examples/check_uv.py -- [report.json] [min_score] [profile]
#
# Exit codes: 0 = all meshes at or above min_score (default 60), 1 = below.
import json
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "uv_gate_inspector"))
import gates_core

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
report_path = argv[0] if argv else "uvgate_report.json"
min_score = int(argv[1]) if len(argv) > 1 else 60
profile = argv[2] if len(argv) > 2 else gates_core.DEFAULT_PROFILE

rows = []
worst = 100
for o in bpy.data.objects:
    if o.type != "MESH" or not o.data.uv_layers or len(o.data.polygons) < 4:
        continue
    m = gates_core.measure(o.data)
    r = gates_core.evaluate(m, profile=profile)
    score = r.get("score", 0)
    worst = min(worst, score)
    rows.append({"object": o.name, "score": score, "caps": r.get("caps", []),
                 "fails": [g["key"] for g in r.get("gates", []) if g["status"] == "FAIL"],
                 "metrics": m})
    print(f"{'FAIL' if score < min_score else 'ok  '} {score:3d} {o.name}")

rows.sort(key=lambda x: x["score"])
with open(report_path, "w", encoding="utf-8") as fh:
    json.dump({"blend": bpy.data.filepath, "min_score": min_score, "profile": profile,
               "worst": worst, "rows": rows}, fh, ensure_ascii=False, indent=1)
print(f"checked {len(rows)} meshes, worst {worst}, report: {report_path}")
sys.exit(0 if worst >= min_score else 1)
