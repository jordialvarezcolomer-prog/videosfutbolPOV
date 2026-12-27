"""Tira de fotogramas:  python preview_anim.py salida.png personaje_id clip [clip...] [--n=7] [--view=side|front]"""
import json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import bpy
from mathutils import Vector
import export_animations as ea, build_character as bc
arg = [a for a in sys.argv[1:] if not a.startswith("--")]; opt = dict(a[2:].split("=") for a in sys.argv[1:] if a.startswith("--"))
out, pid, clips = arg[0], arg[1], arg[2:]; n = int(opt.get("n", 7)); view = opt.get("view", "side")
bpy.ops.wm.read_factory_settings(use_empty=True)
prof = json.loads((bc.CHAR / pid / "profile.json").read_text())["generated"]; rig = ea.Rig(prof["rest_joints_m"])
bpy.ops.import_scene.gltf(filepath=str(bc.CHAR / pid / prof["glb"]))
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE"); src = [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == arm]
sc = bpy.context.scene; dx, dz = 1.5, 2.15
for r, c in enumerate(clips):
    pose, T, loop = ea.CLIPS[c]
    for i in range(n):
        L, z, _, _ = rig.solve(pose(T * i / (n if loop else n - 1)))
        for b, q in L.items():
            pb = arm.pose.bones[b]; R = pb.bone.matrix_local.to_quaternion(); pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = R.inverted() @ q @ R
        pb = arm.pose.bones["root"]; pb.location = pb.bone.matrix_local.to_quaternion().inverted() @ Vector((0, 0, z - rig.J["root"].z))
        bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
        for o in src:
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); k = bpy.data.objects.new("k", me); sc.collection.objects.link(k)
            k.matrix_world = o.matrix_world
            h = bpy.data.objects.new("e", None); sc.collection.objects.link(h); k.parent = h
            h.rotation_euler.z = math.radians({"side": -90, "front": 0, "q": -50}[view]); h.location = (i * dx, 0, -r * dz)
for o in src: o.hide_render = True
for o in bpy.data.objects:
    if o.name.startswith("Icosphere"): o.hide_render = True
gm = bpy.data.materials.new("g"); gm.diffuse_color = (.1, .3, .1, 1)
for r in range(len(clips)):
    bpy.ops.mesh.primitive_cube_add(location=(n * dx / 2, 0, -r * dz - .01)); g = bpy.context.object; g.scale = (n * dx, 3, .01)
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.5, .55, .62, 1)
l = bpy.data.lights.new("s", "SUN"); l.energy = 3; o = bpy.data.objects.new("s", l); o.rotation_euler = (.7, .3, 0); sc.collection.objects.link(o)
c = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", c); sc.collection.objects.link(co); sc.camera = co; c.type = "ORTHO"
wd, ht = n * dx, len(clips) * dz; c.ortho_scale = max(wd, ht)
co.location = ((n - 1) * dx / 2, -12, dz / 2 - (len(clips) - 1) * dz / 2 - .1); co.rotation_euler = (math.pi / 2, 0, 0)
sc.render.resolution_x = 1800; sc.render.resolution_y = int(1800 * ht / wd); sc.render.engine = "CYCLES"; sc.cycles.samples = 6; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 2
sc.cycles.transparent_max_bounces = 16; sc.render.threads_mode = "FIXED"; sc.render.threads = 2
sc.render.filepath = out; bpy.ops.render.render(write_still=True)
