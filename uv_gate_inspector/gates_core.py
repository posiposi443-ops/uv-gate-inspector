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

# Gate definitions: (key, label, unit, pass_limit, warn_limit, direction)
# direction 'le' = lower is better, 'ge' = higher is better.
GATE_DEFS = [
    ("angle_dist_deg",   "Distortion (angle)", "deg",  4.0,  10.0, "le"),
    ("area_dist_log2",   "Distortion (area)",  "log2", 0.15, 0.50, "le"),
    ("overlap_pct",      "Overlap",            "%",    0.10, 1.00, "le"),
    ("texel_cv",         "Texel density CV",   "",     0.15, 0.35, "le"),
    ("seam_visible_pct", "Visible seams",      "%",    30.0, 60.0, "le"),
    ("fill_pct",         "UV space fill",      "%",    60.0, 40.0, "ge"),
]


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
    acc = np.zeros((RES, RES), dtype=np.uint16)
    uv_min = tris.min(axis=(0, 1)) if len(tris) else np.zeros(2)
    uv_max = tris.max(axis=(0, 1)) if len(tris) else np.zeros(2)
    for t in tris:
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
    covered = int((acc >= 1).sum())
    over = int((acc >= 2).sum())
    overlap_pct = over / covered * 100.0 if covered else 0.0
    fill_pct = covered / (RES * RES) * 100.0

    bm.free()
    return {
        "faces": nf,
        "islands": len(islands),
        "flipped_faces": flipped,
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


def evaluate(m):
    """Raw metrics -> gate verdict list and an aggregate 0-100 score."""
    if "error" in m:
        return {"error": m["error"], "gates": [], "score": 0}
    gates = []
    score = 0.0
    for key, label, unit, p, wl, direction in GATE_DEFS:
        v = m[key]
        if direction == "le":
            status = "PASS" if v <= p else ("WARN" if v <= wl else "FAIL")
        else:
            status = "PASS" if v >= p else ("WARN" if v >= wl else "FAIL")
        score += {"PASS": 1.0, "WARN": 0.5, "FAIL": 0.0}[status]
        gates.append({"key": key, "label": label, "value": v, "unit": unit, "status": status})
    return {"gates": gates, "score": round(score / len(GATE_DEFS) * 100)}
