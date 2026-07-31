# SPDX-License-Identifier: GPL-3.0-or-later
# UV Gate Inspector — score UV maps against six numeric quality gates.
bl_info = {
    "name": "UV Gate Inspector",
    "author": "posi_posi8",
    "version": (0, 3, 0),
    "blender": (4, 2, 0),
    "location": "3D View > Sidebar > UV Gates",
    "description": "Score UVs: distortion, overlap, texel density, seams, fill, fragmentation & flips — per workflow profile",
    "category": "UV",
}

import json

import bpy
from bpy.props import (CollectionProperty, EnumProperty, IntProperty,
                       StringProperty)

from . import gates_core


class UVGateResult(bpy.types.PropertyGroup):
    label: StringProperty()
    value_str: StringProperty()
    status: StringProperty()


class UVGATE_OT_inspect(bpy.types.Operator):
    """Measure the active object's UVs against all quality gates"""
    bl_idname = "uvgate.inspect"
    bl_label = "Inspect UV"
    bl_options = {"REGISTER"}

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.type == "MESH"

    def execute(self, context):
        obj = context.active_object
        if obj.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        m = gates_core.measure(obj.data)
        res = gates_core.evaluate(m, profile=context.scene.uvgate_profile)
        scn = context.scene
        scn.uvgate_results.clear()
        if "error" in res:
            self.report({"ERROR"}, f"Cannot measure: {res['error']}")
            scn.uvgate_score = 0
            scn.uvgate_object = obj.name
            return {"CANCELLED"}
        for g in res["gates"]:
            item = scn.uvgate_results.add()
            item.label = g["label"]
            item.value_str = f"{g['value']}{g['unit']}"
            item.status = g["status"]
        scn.uvgate_score = res["score"]
        scn.uvgate_object = obj.name
        scn.uvgate_raw_json = json.dumps(
            {"object": obj.name, "metrics": m, **res}, ensure_ascii=False)
        scn.uvgate_caps = ", ".join(res.get("caps", []))
        item = scn.uvgate_results.add()
        item.label = "Islands / shells / flipped"
        item.value_str = f"{m['islands']} / {m['shells']} / {m['flipped_faces']}"
        item.status = "INFO"
        return {"FINISHED"}


class UVGATE_OT_export(bpy.types.Operator):
    """Write the last inspection result to a JSON file next to the .blend"""
    bl_idname = "uvgate.export_json"
    bl_label = "Export JSON"

    @classmethod
    def poll(cls, context):
        return bool(context.scene.uvgate_raw_json)

    def execute(self, context):
        path = bpy.path.abspath("//uvgate_report.json")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(context.scene.uvgate_raw_json)
        self.report({"INFO"}, f"Saved: {path}")
        return {"FINISHED"}


_ICONS = {"PASS": "CHECKMARK", "WARN": "ERROR", "FAIL": "CANCEL",
          "INFO": "INFO", "OFF": "RADIOBUT_OFF"}


class UVGATE_PT_panel(bpy.types.Panel):
    bl_label = "UV Gate Inspector"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "UV Gates"

    def draw(self, context):
        layout = self.layout
        scn = context.scene
        col = layout.column()
        col.prop(scn, "uvgate_profile", text="Profile")
        col.operator("uvgate.inspect", icon="VIEWZOOM")
        if scn.uvgate_object:
            col.label(text=f"Object: {scn.uvgate_object}")
            row = col.row()
            row.scale_y = 1.4
            row.label(text=f"Score {scn.uvgate_score}/100",
                      icon="CHECKMARK" if scn.uvgate_score >= 80 else "ERROR")
            if scn.uvgate_caps:
                col.label(text=f"Capped by: {scn.uvgate_caps}", icon="CANCEL")
            box = col.box()
            for item in scn.uvgate_results:
                row = box.row(align=True)
                if item.status == "OFF":
                    row.enabled = False
                row.label(text=item.label, icon=_ICONS.get(item.status, "DOT"))
                row.label(text=item.value_str)
                if item.status not in ("INFO",):
                    row.label(text=item.status)
            col.operator("uvgate.export_json", icon="FILE_TICK")


_CLASSES = (UVGateResult, UVGATE_OT_inspect, UVGATE_OT_export, UVGATE_PT_panel)


def register():
    for c in _CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.uvgate_results = CollectionProperty(type=UVGateResult)
    bpy.types.Scene.uvgate_score = IntProperty(default=0, min=0, max=100)
    bpy.types.Scene.uvgate_object = StringProperty(default="")
    bpy.types.Scene.uvgate_raw_json = StringProperty(default="")
    bpy.types.Scene.uvgate_caps = StringProperty(default="")
    bpy.types.Scene.uvgate_profile = EnumProperty(
        name="Profile",
        description="Workflow the UVs are judged for",
        items=[("bake", "Bake / unique texture", "Overlap and out-of-tile UVs are fatal"),
               ("handpaint", "Hand painting", "Fragmentation and visible seams weigh most"),
               ("tiling", "Tiling material", "Overlap, fill and out-of-tile UVs are fine"),
               ("lightmap", "Lightmap", "Atomization is fine, overlap is strictly fatal")],
        default="bake")


def unregister():
    for c in reversed(_CLASSES):
        bpy.utils.unregister_class(c)
    del bpy.types.Scene.uvgate_results
    del bpy.types.Scene.uvgate_score
    del bpy.types.Scene.uvgate_object
    del bpy.types.Scene.uvgate_raw_json
    del bpy.types.Scene.uvgate_caps
    del bpy.types.Scene.uvgate_profile
