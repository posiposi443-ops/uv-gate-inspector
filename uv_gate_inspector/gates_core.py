# SPDX-License-Identifier: GPL-3.0-or-later
# UV Gate Inspector — measurement core.
# Shared by the addon UI, headless CLI, and MCP callers. No LLM, no network:
# plain bmesh geometry math and a numpy rasterizer. Deterministic.
import bmesh
import math
import numpy as np

RES = 1024          # rasterization resolution for overlap / fill
TEX = 1024          # reference texture size for texel density (px)
UV_EPS = 1e-5

# Metric curves: (key, label, unit, ideal, zero, direction)
# Each metric maps to a continuous quality q in [0,1]: q=1 at/beyond `ideal`,
# q=0 at/beyond `zero`, linear in between. Continuous curves mean there is no
# threshold to game by 0.01. Weights and fatal caps live in PROFILES below,
# because what counts as a defect depends on what the UVs are for.
METRIC_DEFS = [
    ("angle_dist_deg",   "Distortion (angle)", "deg",  2.0,  25.0,  "le"),
    ("area_dist_log2",   "Distortion (area)",  "log2", 0.05, 1.2,   "le"),
    ("overlap_pct",      "Overlap",            "%",    0.05, 8.0,   "le"),
    ("texel_cv",         "Texel density CV",   "",     0.08, 0.8,   "le"),
    ("seam_visible_pct", "Visible seams",      "%",    20.0, 110.0, "le"),
    ("fill_pct",         "UV space fill",      "%",    60.0, 20.0,  "ge"),
    ("frag_ratio",       "Fragmentation",      "",     0.2,  2.5,   "le"),
    ("flipped_pct",      "Flipped faces",      "%",    0.1,  3.0,   "le"),
]

# Purpose profiles. The same layout can be correct for one workflow and fatal
# for another: stacked mirrored UVs double texture resolution for a symmetric
# character but break baking; tiling UVs live outside 0-1 by design; lightmap
# UVs are legitimately atomized. A profile picks the weights (summing to 1 —
# a metric absent here is measured and reported but not scored) and the caps:
# fatal defects that clamp the score outright, the way a reviewer rejects a
# layout. Every triggered cap is reported next to the score.
PROFILES = {
    # unique texturing + baking (default): everything matters, overlap is fatal
    "bake": {
        "weights": {"angle_dist_deg": 0.16, "area_dist_log2": 0.16,
                    "overlap_pct": 0.16, "texel_cv": 0.09,
                    "seam_visible_pct": 0.07, "fill_pct": 0.12,
                    "frag_ratio": 0.16, "flipped_pct": 0.08},
        "caps": [
            ("overlap_pct",    ">", 15.0, 15, "overlap"),
            ("overlap_pct",    ">", 2.0,  40, "overlap"),
            ("stacked_mirror_pct", ">", 5.0, 40, "stacked mirrored UVs"),
            ("angle_dist_deg", ">", 30.0, 25, "angle distortion"),
            ("area_dist_log2", ">", 2.5,  25, "area distortion"),
            ("area_dist_log2", ">", 0.5,  65, "area distortion"),
            ("frag_ratio",     ">", 3.0,  40, "fragmentation"),
            ("frag_ratio",     ">", 2.0,  55, "fragmentation"),
            ("fill_pct",       "<", 25.0, 70, "poor fill"),
            ("uv_outside_pct", ">", 10.0, 40, "UVs outside 0-1"),
        ],
    },
    # hand painting: fragmentation and visible seams are the enemy
    "handpaint": {
        "weights": {"angle_dist_deg": 0.14, "area_dist_log2": 0.12,
                    "overlap_pct": 0.14, "texel_cv": 0.08,
                    "seam_visible_pct": 0.14, "fill_pct": 0.08,
                    "frag_ratio": 0.22, "flipped_pct": 0.08},
        "caps": [
            ("overlap_pct",    ">", 15.0, 15, "overlap"),
            ("overlap_pct",    ">", 2.0,  40, "overlap"),
            ("stacked_mirror_pct", ">", 5.0, 40, "stacked mirrored UVs"),
            ("angle_dist_deg", ">", 30.0, 25, "angle distortion"),
            ("area_dist_log2", ">", 2.5,  25, "area distortion"),
            ("frag_ratio",     ">", 3.0,  40, "fragmentation"),
            ("frag_ratio",     ">", 2.0,  55, "fragmentation"),
            ("uv_outside_pct", ">", 10.0, 40, "UVs outside 0-1"),
        ],
    },
    # tiling materials: overlap, fill and out-of-tile UVs are non-issues
    "tiling": {
        "weights": {"angle_dist_deg": 0.22, "area_dist_log2": 0.22,
                    "texel_cv": 0.18, "seam_visible_pct": 0.18,
                    "frag_ratio": 0.12, "flipped_pct": 0.08},
        "caps": [
            ("angle_dist_deg", ">", 30.0, 25, "angle distortion"),
            ("area_dist_log2", ">", 2.5,  25, "area distortion"),
            ("area_dist_log2", ">", 0.5,  65, "area distortion"),
        ],
    },
    # lightmap UVs: atomization is normal, overlap is strictly fatal
    "lightmap": {
        "weights": {"angle_dist_deg": 0.12, "area_dist_log2": 0.12,
                    "overlap_pct": 0.30, "texel_cv": 0.16,
                    "fill_pct": 0.20, "flipped_pct": 0.10},
        "caps": [
            ("overlap_pct",    ">", 5.0, 10, "overlap"),
            ("overlap_pct",    ">", 0.5, 30, "overlap"),
            ("uv_outside_pct", ">", 1.0, 30, "UVs outside 0-1"),
            ("angle_dist_deg", ">", 30.0, 25, "angle distortion"),
            ("area_dist_log2", ">", 2.5,  25, "area distortion"),
        ],
    },
}

DEFAULT_PROFILE = "bake"


def _uv_continuous(e, uvl):
    """True if UVs are continuous across this edge (i.e. not an island border)."""
    ls = e.link_loops
    if len(ls) != 2:
        return False
    la, lb = ls
    a0 = la[uvl].uv
    a1 = la.link_loop_next[uvl].uv
    b0 = lb[uvl].uv
    b1 = lb.link_loop_next[uvl].uv
    if la.vert == lb.link_loop_next.vert:
        return (a0 - b1).length < UV_EPS and (a1 - b0).length < UV_EPS
    return (a0 - b0).length < UV_EPS and (a1 - b1).length < UV_EPS


def _face_uv_area_signed(f, uvl):
    uvs = [l[uvl].uv for l in f.loops]
    n = len(uvs)
    s = 0.0
    for i in range(n):
        j = (i + 1) % n
        s += uvs[i].x * uvs[j].y - uvs[j].x * uvs[i].y
    return s / 2.0


def measure(me):
    """Take a mesh datablock, return a dict of raw metrics (gates via evaluate())."""
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv.active
    if uvl is None:
        bm.free()
        return {"error": "NO_UV"}
    bm.faces.index_update()
    faces = list(bm.faces)
    nf = len(faces)
    if nf == 0:
        bm.free()
        return {"error": "NO_FACES"}

    # ---- island split (union-find over UV continuity) ----
    parent = list(range(nf))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    seam_edges = []          # effective seams: two faces meet but UVs split
    for e in bm.edges:
        lf = e.link_faces
        if len(lf) == 2:
            if _uv_continuous(e, uvl):
                union(lf[0].index, lf[1].index)
            else:
                seam_edges.append(e)

    # shells: mesh-connectivity components, ignoring UVs. An object made of N
    # separate parts cannot have fewer than N islands, so fragmentation is
    # measured as islands in excess of shells.
    sh_parent = list(range(nf))

    def sh_find(x):
        while sh_parent[x] != x:
            sh_parent[x] = sh_parent[sh_parent[x]]
            x = sh_parent[x]
        return x

    for e in bm.edges:
        lf = e.link_faces
        for g in lf[1:]:
            ra, rb = sh_find(lf[0].index), sh_find(g.index)
            if ra != rb:
                sh_parent[rb] = ra
    shells = len({sh_find(i) for i in range(nf)})

    # ---- per-face areas and distortion ----
    a3 = np.zeros(nf)
    auv_signed = np.zeros(nf)
    for f in faces:
        a3[f.index] = f.calc_area()
        auv_signed[f.index] = _face_uv_area_signed(f, uvl)
    auv = np.abs(auv_signed)
    tot3 = a3.sum()
    totuv = auv.sum()
    if tot3 <= 0 or totuv <= 0:
        bm.free()
        return {"error": "DEGENERATE"}

    # flipped faces (UV winding opposite to the majority)
    majority = 1.0 if (auv_signed > 0).sum() >= nf / 2 else -1.0
    flipped = int((np.sign(auv_signed) == -majority).sum())

    # area distortion: |log2((uv share)/(3d share))|, 3D-area weighted mean
    valid = (a3 > 1e-12) & (auv > 1e-14)
    ratio = (auv[valid] / totuv) / (a3[valid] / tot3)
    area_dist = np.abs(np.log2(ratio))
    w = a3[valid] / a3[valid].sum()
    area_dist_mean = float((area_dist * w).sum())

    # angle distortion: per-corner |3D angle - UV angle|, angle weighted
    diffs, ws = [], []
    for f in faces:
        loops = list(f.loops)
        n = len(loops)
        for i, l in enumerate(loops):
            try:
                ang3 = l.calc_angle()
            except ValueError:
                continue
            pu = loops[i - 1][uvl].uv
            cu = l[uvl].uv
            nu = loops[(i + 1) % n][uvl].uv
            v1 = pu - cu
            v2 = nu - cu
            if v1.length < 1e-9 or v2.length < 1e-9:
                continue
            anguv = v1.angle(v2)
            diffs.append(abs(ang3 - anguv))
            ws.append(ang3)
    if diffs:
        d = np.array(diffs)
        wv = np.array(ws)
        angle_dist_deg = float(math.degrees((d * wv).sum() / wv.sum()))
    else:
        angle_dist_deg = 180.0

    # ---- islands and texel density ----
    isl = {}
    for f in faces:
        isl.setdefault(find(f.index), []).append(f.index)
    islands = list(isl.values())
    dens, dweights = [], []
    for idxs in islands:
        ia3 = a3[idxs].sum()
        iuv = auv[idxs].sum()
        if ia3 > 1e-12 and iuv > 1e-14:
            dens.append(math.sqrt(iuv / ia3) * TEX)
            dweights.append(ia3)
    if dens:
        dens = np.array(dens)
        dw = np.array(dweights)
        dw = dw / dw.sum()
        dmean = float((dens * dw).sum())
        dstd = math.sqrt(float((dw * (dens - dmean) ** 2).sum()))
        texel_cv = dstd / dmean if dmean > 0 else 99.0
    else:
        dmean, texel_cv = 0.0, 99.0

    # ---- seam visibility ----
    # A seam counts as "hidden" on a sharp crease (face angle >= 44 deg) or in a
    # concave valley (signed angle <= -8 deg). This is a geometric proxy: it has
    # no notion of viewpoint, so treat it as a hint, not a verdict (see README).
    seam_total = 0.0
    seam_visible = 0.0
    for e in seam_edges:
        ln = e.calc_length()
        seam_total += ln
        try:
            ang = e.calc_face_angle_signed()
        except ValueError:
            seam_visible += ln
            continue
        hidden = abs(ang) >= math.radians(44.0) or ang <= -math.radians(8.0)
        if not hidden:
            seam_visible += ln
    seam_visible_pct = (seam_visible / seam_total * 100.0) if seam_total > 0 else 0.0
    total_edge_len = sum(e.calc_length() for e in bm.edges)
    seam_len_pct = (seam_total / total_edge_len * 100.0) if total_edge_len > 0 else 0.0

    # ---- rasterize: overlap & fill ----
    bmesh.ops.triangulate(bm, faces=bm.faces)
    uvl = bm.loops.layers.uv.active
    tris = np.array(
        [[(l[uvl].uv.x, l[uvl].uv.y) for l in f.loops] for f in bm.faces if len(f.loops) == 3],
        dtype=np.float64,
    )
    tri_sign = np.array([1.0 if ((t[1][0]-t[0][0])*(t[2][1]-t[0][1])
                                 - (t[2][0]-t[0][0])*(t[1][1]-t[0][1])) > 0 else -1.0
                         for t in tris]) if len(tris) else np.zeros(0)
    tri_maj = 1.0 if (tri_sign > 0).sum() >= len(tri_sign) / 2 else -1.0
    acc_maj = np.zeros((RES, RES), dtype=bool)
    acc_min = np.zeros((RES, RES), dtype=bool)
    acc = np.zeros((RES, RES), dtype=np.uint16)
    uv_min = tris.min(axis=(0, 1)) if len(tris) else np.zeros(2)
    uv_max = tris.max(axis=(0, 1)) if len(tris) else np.zeros(2)

    def _clip_half(poly, axis, sign, val):
        out = []
        n = len(poly)
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            ia = sign * (a[axis] - val) <= 0
            ib = sign * (b[axis] - val) <= 0
            if ia:
                out.append(a)
            if ia != ib:
                t = (val - a[axis]) / (b[axis] - a[axis])
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        return out

    def _poly_area(poly):
        s = 0.0
        n = len(poly)
        for i in range(n):
            j = (i + 1) % n
            s += poly[i][0] * poly[j][1] - poly[j][0] * poly[i][1]
        return abs(s) / 2.0

    outside_area = 0.0
    for t in tris:
        if t.min() < 0.0 or t.max() > 1.0:
            poly = [tuple(p) for p in t]
            for axis, sign, val in ((0, -1, 0.0), (0, 1, 1.0), (1, -1, 0.0), (1, 1, 1.0)):
                if poly:
                    poly = _clip_half(poly, axis, sign, val)
            outside_area += _poly_area([tuple(p) for p in t]) - (_poly_area(poly) if poly else 0.0)
    for ti, t in enumerate(tris):
        x0 = max(int(np.floor(t[:, 0].min() * RES)), 0)
        x1 = min(int(np.ceil(t[:, 0].max() * RES)), RES)
        y0 = max(int(np.floor(t[:, 1].min() * RES)), 0)
        y1 = min(int(np.ceil(t[:, 1].max() * RES)), RES)
        if x1 <= x0 or y1 <= y0:
            continue
        xs = (np.arange(x0, x1) + 0.5) / RES
        ys = (np.arange(y0, y1) + 0.5) / RES
        gx, gy = np.meshgrid(xs, ys)
        d = ((t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1])
             - (t[2, 0] - t[0, 0]) * (t[1, 1] - t[0, 1]))
        if abs(d) < 1e-14:
            continue
        w1 = ((gx - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (gy - t[0, 1])) / d
        w2 = ((t[1, 0] - t[0, 0]) * (gy - t[0, 1]) - (gx - t[0, 0]) * (t[1, 1] - t[0, 1])) / d
        inside = (w1 > 1e-9) & (w2 > 1e-9) & (w1 + w2 < 1 - 1e-9)
        acc[y0:y1, x0:x1][inside] += 1
        (acc_maj if tri_sign[ti] == tri_maj else acc_min)[y0:y1, x0:x1][inside] = True
    covered = int((acc >= 1).sum())
    over = int((acc >= 2).sum())
    overlap_pct = over / covered * 100.0 if covered else 0.0
    fill_pct = covered / (RES * RES) * 100.0
    # stacked mirror: share of the covered UV area where flipped and normal
    # windings collide (mirror-stacking). Normalised by total coverage, not by
    # the flipped area — a handful of stray flipped triangles inside the layout
    # must not read as full-blown stacking. Flipped-but-unique UVs are benign;
    # flipped-and-stacked breaks baking.
    stacked_mirror_pct = ((acc_maj & acc_min).sum() / covered * 100.0) if covered else 0.0

    bm.free()
    return {
        "faces": nf,
        "islands": len(islands),
        "shells": shells,
        "flipped_faces": flipped,
        "flipped_pct": round(flipped / nf * 100.0, 3),
        "frag_ratio": round(max(0, len(islands) - shells) / math.sqrt(nf), 3),
        "uv_outside_pct": round(outside_area / totuv * 100.0, 2) if totuv else 0.0,
        "stacked_mirror_pct": round(stacked_mirror_pct, 1),
        "angle_dist_deg": round(angle_dist_deg, 3),
        "area_dist_log2": round(area_dist_mean, 4),
        "overlap_pct": round(overlap_pct, 3),
        "texel_density_px_per_unit": round(dmean, 1),
        "texel_cv": round(texel_cv, 4),
        "seam_visible_pct": round(seam_visible_pct, 1),
        "seam_len_pct": round(seam_len_pct, 2),
        "fill_pct": round(fill_pct, 1),
        "uv_bounds": [round(float(v), 3) for v in (*uv_min, *uv_max)],
    }


def evaluate(m, profile=DEFAULT_PROFILE):
    """Raw metrics -> per-gate qualities, fatal-defect caps, and a 0-100 score.

    `profile` picks the workflow the UVs are judged for ("bake", "handpaint",
    "tiling", "lightmap"). Metrics outside the profile's weights are reported
    with status OFF and do not affect the score.
    """
    if "error" in m:
        return {"error": m["error"], "gates": [], "caps": [], "score": 0,
                "profile": profile}
    prof = PROFILES[profile]
    weights = prof["weights"]
    gates = []
    total = 0.0
    for key, label, unit, ideal, zero, direction in METRIC_DEFS:
        v = m[key]
        if direction == "le":
            q = 1.0 if v <= ideal else (0.0 if v >= zero else (zero - v) / (zero - ideal))
        else:
            q = 1.0 if v >= ideal else (0.0 if v <= zero else (v - zero) / (ideal - zero))
        w = weights.get(key, 0.0)
        total += w * q
        if w == 0.0:
            status = "OFF"
        else:
            status = "PASS" if q >= 0.75 else ("WARN" if q >= 0.4 else "FAIL")
        gates.append({"key": key, "label": label, "value": v, "unit": unit,
                      "status": status, "q": round(q, 3)})
    score = total * 100.0
    caps = []
    for key, op, th, cap, label in prof["caps"]:
        hit = m[key] > th if op == ">" else m[key] < th
        if hit and score > cap:
            score = cap
            if label not in caps:
                caps.append(label)
    return {"gates": gates, "caps": caps, "score": round(score), "profile": profile}
