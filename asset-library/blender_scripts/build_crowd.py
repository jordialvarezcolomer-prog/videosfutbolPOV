"""Aficionados de cuerpo humano (≈900 triángulos por postura) → props/crowd_people.glb

Parte de un jugador de la biblioteca, lo viste de calle con color por vértice (R: 0 ropa, .25 piel, .5 pelo, .75 pantalón, 1 bufanda) y lo reduce.
"""
import math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import bpy
from mathutils import Quaternion, Vector
import mhdata as mh

SRC = mh.LIB / "characters" / "zambrotta_2007" / "zambrotta_2007.glb"; X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)); q = lambda ax, d: Quaternion(ax, math.radians(d))


def arms(sh, sa, el, inn=0):
    """sh: elevación al frente, sa: separación lateral, el: codo, inn: giro hacia dentro."""
    d = {}
    for sd, m in (("L", 1), ("R", -1)):
        d[f"upperarm01_{sd}"] = q(X, -sh) @ q(Y, m * (38 - sa)) @ q(Z, -m * inn); d[f"lowerarm01_{sd}"] = q(X, -el)
    return d


legs = lambda hip, kn, ab=4: {f"upperleg01_{s}": q(X, -hip) @ q(Y, -m * ab) for s, m in (("L", 1), ("R", -1))} | {f"lowerleg01_{s}": q(X, kn) for s in "LR"}
POSES = {
    "sit": legs(84, 86, 7) | arms(34, 2, 62, 24) | {"spine02": q(X, 10), "head": q(X, -6)},
    "sit_lean": legs(86, 80, 9) | arms(52, 0, 74, 30) | {"spine04": q(X, 14), "spine02": q(X, 16), "head": q(X, -20)},
    "stand": legs(2, 4) | arms(6, 4, 14),
    "clap": legs(4, 8) | arms(52, 6, 72, 42) | {"spine02": q(X, 6)},
    "cheer": legs(2, 6, 7) | arms(160, 26, 22) | {"spine02": q(X, -8), "head": q(X, -12)},
    "fist": legs(8, 16, 7) | arms(128, 36, 78) | {"spine02": q(X, -4)},
}


def main():
    out = []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for name, pose in POSES.items():
        before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=str(SRC)); new = [o for o in bpy.data.objects if o not in before]; arm = next(o for o in new if o.type == "ARMATURE"); keep = []
        arm.animation_data_clear()
        for b in arm.pose.bones:
            b.rotation_mode = "QUATERNION"; r = pose.get(b.name)
            if r: M = b.bone.matrix_local.to_quaternion(); b.rotation_quaternion = M.inverted() @ r @ M
        bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
        for o in new:
            if o.type != "MESH" or any(k in o.name for k in ("lash", "teeth", "eye", "Icosphere")): continue
            if o.data.shape_keys: o.shape_key_clear()
            vg = {g.index: g.name for g in o.vertex_groups}; part = []
            for v in o.data.vertices:
                w = max(v.groups, key=lambda g: g.weight, default=None); b = vg[w.group] if w else "root"; mat = o.name.lower()
                part.append(.5 if "hair" in mat or "brow" in mat else 0. if "jersey" in mat else .25 if b in ("head", "neck01", "jaw") or b.startswith(("wrist", "finger", "lowerarm")) else .75 if b.startswith(("upperleg", "lowerleg", "foot", "toe")) or (b == "root" and "short" in mat) else 0.)
            dg.update(); e = o.evaluated_get(dg); me = bpy.data.meshes.new_from_object(e); me.transform(o.matrix_world); n = bpy.data.objects.new("p", me); bpy.context.collection.objects.link(n); me.materials.clear()
            for a in list(me.color_attributes): me.color_attributes.remove(a)
            c = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
            for i, p in enumerate(part): c.data[i].color = (p, p, p, 1)
            tri = sum(len(p.vertices) - 2 for p in me.polygons); goal = 300 if "head" in o.name.lower() else 110 if "hair" in o.name.lower() else 330 if tri > 3000 else 200
            if "brow" in o.name.lower(): bpy.data.objects.remove(n); continue
            bpy.context.view_layer.objects.active = n; w = n.modifiers.new("w", "WELD"); w.merge_threshold = .002; m = n.modifiers.new("d", "DECIMATE"); m.ratio = min(1, goal / tri); keep.append(n)
        for n in keep:
            bpy.context.view_layer.objects.active = n; n.select_set(True)
            for m in list(n.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
        for o in new: bpy.data.objects.remove(o)
        with bpy.context.temp_override(active_object=keep[0], object=keep[0], selected_objects=keep, selected_editable_objects=keep): bpy.ops.object.join()
        o = keep[0]; o.name = o.data.name = name; me = o.data; me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.uv_layers.new() if not me.uv_layers else None
        hip = {"sit": .50, "sit_lean": .50}.get(name)
        zmin = min(v.co.z for v in me.vertices)
        for v in me.vertices: v.co.z -= zmin
        o.select_set(False); print(name, sum(len(p.vertices) - 2 for p in me.polygons), "tri", round(max(v.co.z for v in me.vertices), 2), "m")
    bpy.ops.export_scene.gltf(filepath=str(mh.LIB / "props" / "crowd_people.glb"), export_format="GLB", export_yup=True, export_animations=False, export_vertex_color="ACTIVE", export_materials="NONE", export_all_vertex_colors=True)


main()
