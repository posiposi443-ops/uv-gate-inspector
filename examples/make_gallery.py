# SPDX-License-Identifier: GPL-3.0-or-later
# Generate the example gallery: build 9 reproducible test cases from Blender
# primitives, score each with the gates, and render a checker view + UV layout
# for every case. Everything runs headless in one command:
#
#   blender -b --python examples/make_gallery.py
#
# Output: docs/examples/<case>_checker.png, <case>_layout.png, gallery.json
import json
import math
import os
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "uv_gate_inspector"))
import gates_core

OUT = os.path.join(ROOT, "docs", "examples")
os.makedirs(OUT, exist_ok=True)
SIZE = 640


# ---------- scene helpers ----------

def reset_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)


def active():
    return bpy.context.view_layer.objects.active


def edit_all():
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")


def obj_mode():
    bpy.ops.object.mode_set(mode="OBJECT")


def clear_uv(obj):
    while obj.data.uv_layers:
        obj.data.uv_layers.remove(obj.data.uv_layers[0])
    for e in obj.data.edges:
        e.use_seam = False


def mark_seams_by_angle(obj, deg):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            try:
                if e.calc_face_angle() >= math.radians(deg):
                    e.seam = True
            except ValueError:
                pass
    bm.to_mesh(obj.data)
    bm.free()


def unwrap_pack(margin=0.005):
    edit_all()
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.001)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin=margin)
    obj_mode()


def smart_project():
    edit_all()
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin=0.005)
    obj_mode()


# ---------- case builders (each returns the object + an English lesson) ----------

def case_cube_default():
    bpy.ops.mesh.primitive_cube_add()
    return active(), "Blender's default cube UV: clean cross layout, decent baseline."


def case_cylinder_seamed():
    bpy.ops.mesh.primitive_cylinder_add(vertices=32)
    obj = active()
    clear_uv(obj)
    mark_seams_by_angle(obj, 60)          # cap borders
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    side = [e for e in bm.edges
            if abs((e.verts[0].co - e.verts[1].co).normalized().z) > 0.9]
    if side:
        side[0].seam = True               # one vertical cut opens the tube
    bm.to_mesh(obj.data)
    bm.free()
    unwrap_pack()
    return obj, "Textbook cylinder: cap seams + one vertical cut. Near-perfect."


def case_cylinder_no_seam():
    bpy.ops.mesh.primitive_cylinder_add(vertices=32)
    obj = active()
    clear_uv(obj)
    unwrap_pack()
    return obj, "Same cylinder, no seams at all: the unwrap collapses onto itself."


def case_sphere_seamed():
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16)
    obj = active()
    clear_uv(obj)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for e in bm.edges:                    # one meridian as the only seam
        a, b = e.verts[0].co, e.verts[1].co
        if abs(a.x) < 1e-6 and abs(b.x) < 1e-6 and a.y < 0 and b.y < 0:
            e.seam = True
    bm.to_mesh(obj.data)
    bm.free()
    unwrap_pack()
    return obj, "Sphere with a single meridian seam: poles pay the price in area."


def case_sphere_smart():
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16)
    obj = active()
    clear_uv(obj)
    smart_project()
    return obj, "Sphere via Smart UV Project: low distortion, but shattered islands."


def case_suzanne_smart():
    bpy.ops.mesh.primitive_monkey_add()
    obj = active()
    smart_project()
    return obj, "Organic shape via Smart UV: the one-click result on a real head."


def case_scaled_after_unwrap():
    bpy.ops.mesh.primitive_cube_add()
    obj = active()
    obj.scale = (2.5, 1.0, 0.25)
    bpy.ops.object.transform_apply(scale=True)
    return obj, "Cube stretched AFTER unwrapping: silent area distortion. Very common."


def case_mirrored_overlap():
    me = bpy.data.meshes.new("m")
    bm = bmesh.new()
    for sx in (1, -1):
        vs = [bm.verts.new((sx * x, y, 0)) for x, y in ((0.1, 0), (1, 0), (1, 1), (0.1, 1))]
        bm.faces.new(vs if sx > 0 else vs[::-1])
    bm.to_mesh(me)
    obj = bpy.data.objects.new("SUBJECT", me)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    uvl = me.uv_layers.new()
    quad = [(0.05, 0.05), (0.95, 0.05), (0.95, 0.95), (0.05, 0.95)]
    for p in me.polygons:
        for li, uv in zip(p.loop_indices, quad):
            uvl.data[li].uv = uv
    return obj, "Mirrored shells stacked on the same UVs: 100% overlap. Fine for tiling textures, fatal for baking."


def case_uv_outside():
    bpy.ops.mesh.primitive_cube_add()
    obj = active()
    uvl = obj.data.uv_layers.active
    for d in uvl.data:
        d.uv = (d.uv[0] + 0.4, d.uv[1] + 0.4)
    return obj, "UVs pushed outside the 0-1 tile: fill collapses, bounds tell you why."


CASES = [
    ("cube_default", case_cube_default),
    ("cylinder_seamed", case_cylinder_seamed),
    ("cylinder_no_seam", case_cylinder_no_seam),
    ("sphere_seamed", case_sphere_seamed),
    ("sphere_smart", case_sphere_smart),
    ("suzanne_smart", case_suzanne_smart),
    ("scaled_after_unwrap", case_scaled_after_unwrap),
    ("mirrored_overlap", case_mirrored_overlap),
    ("uv_outside", case_uv_outside),
]


# ---------- rendering ----------

def render_checker(obj, path):
    scn = bpy.context.scene
    img = bpy.data.images.get("checker") or bpy.data.images.new("checker", 1024, 1024)
    img.generated_type = "COLOR_GRID"
    mat = bpy.data.materials.new("CheckerMat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    em = nt.nodes.new("ShaderNodeEmission")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    obj.data.materials.clear()
    obj.data.materials.append(mat)

    world = bpy.data.worlds.get("W") or bpy.data.worlds.new("W")
    scn.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.03, 0.03, 0.035, 1)

    bbox = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    center = sum(bbox, Vector()) / 8
    radius = max((p - center).length for p in bbox)
    cd = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cd)
    scn.collection.objects.link(cam)
    scn.camera = cam
    cd.angle = math.radians(35)
    az, el = math.radians(-35), math.radians(22)
    d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    cam.location = center + d * (radius / math.tan(cd.angle / 2) * 1.15)
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()

    scn.render.engine = "CYCLES"
    scn.cycles.samples = 32
    scn.cycles.use_denoising = False
    scn.cycles.device = "CPU"
    scn.render.resolution_x = scn.render.resolution_y = SIZE
    scn.render.filepath = path
    bpy.ops.render.render(write_still=True)


def render_layout(obj, path):
    """Draw the UV wireframe into a PNG using only bpy + numpy (no PIL)."""
    S = SIZE
    buf = np.full((S, S, 3), (0.07, 0.07, 0.09), dtype=np.float32)
    for g in range(1, 8):                 # grid
        buf[g * S // 8, :] = (0.15, 0.15, 0.17)
        buf[:, g * S // 8] = (0.15, 0.15, 0.17)
    uvl = obj.data.uv_layers.active
    lo, hi = -0.25, 1.25                  # show a bit outside the tile
    span = hi - lo

    def px(u, v):
        return ((u - lo) / span * (S - 1), (v - lo) / span * (S - 1))

    t0 = px(0, 0)
    t1 = px(1, 1)
    buf[int(t0[1]), int(t0[0]):int(t1[0])] = (0.35, 0.35, 0.4)   # tile border
    buf[int(t1[1]), int(t0[0]):int(t1[0])] = (0.35, 0.35, 0.4)
    buf[int(t0[1]):int(t1[1]), int(t0[0])] = (0.35, 0.35, 0.4)
    buf[int(t0[1]):int(t1[1]), int(t1[0])] = (0.35, 0.35, 0.4)

    for p in obj.data.polygons:
        uvs = [uvl.data[li].uv for li in p.loop_indices]
        for i in range(len(uvs)):
            a, b = uvs[i], uvs[(i + 1) % len(uvs)]
            ax, ay = px(a[0], a[1])
            bx, by = px(b[0], b[1])
            n = max(2, int(math.hypot(bx - ax, by - ay)))
            for t in range(n + 1):
                x = ax + (bx - ax) * t / n
                y = ay + (by - ay) * t / n
                if 0 <= x < S and 0 <= y < S:
                    buf[int(y), int(x)] = (0.63, 0.78, 0.92)

    img = bpy.data.images.new("layout", S, S)
    rgba = np.ones((S, S, 4), dtype=np.float32)
    rgba[:, :, :3] = buf
    img.pixels = rgba.ravel()
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


# ---------- run ----------

report = []
for name, build in CASES:
    reset_scene()
    obj, lesson = build()
    obj.name = "SUBJECT"
    m = gates_core.measure(obj.data)
    r = gates_core.evaluate(m)          # default profile ("bake")
    profiles = {p: gates_core.evaluate(m, profile=p)["score"]
                for p in gates_core.PROFILES}
    render_layout(obj, os.path.join(OUT, f"{name}_layout.png"))
    render_checker(obj, os.path.join(OUT, f"{name}_checker.png"))
    report.append({"case": name, "lesson": lesson, "score": r.get("score", 0),
                   "caps": r.get("caps", []), "profiles": profiles,
                   "gates": r.get("gates", []), "metrics": m})
    print(f"CASE {name}: bake={r.get('score')} profiles={profiles}")

with open(os.path.join(OUT, "gallery.json"), "w", encoding="utf-8") as fh:
    json.dump(report, fh, ensure_ascii=False, indent=1)
print("GALLERY DONE", len(report), "cases ->", OUT)
