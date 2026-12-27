"""Ficha visual de un .glb:  python preview.py salida.png personaje.glb [...] [--face]"""
import sys, math
import bpy
from mathutils import Vector

args = [a for a in sys.argv[1:] if not a.startswith("--")]; face = "--face" in sys.argv
out, files = args[0], args[1:]
rots = next((tuple(int(x) for x in a.split('=')[1].split(',')) for a in sys.argv if a.startswith('--rots=')), (0, 38, 90) if face else (0, 35, 180))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
i = 0
for f in files:
    for rot in rots:
        before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f)
        e = bpy.data.objects.new("h", None); sc.collection.objects.link(e)
        for o in set(bpy.data.objects) - before - {e}:
            if o.type == "MESH" and o.name.startswith("Icosphere"): o.hide_render = True
            if not o.parent: o.parent = e
        e.rotation_euler.z = math.radians(rot); e.location.x = i * (.42 if face else 1.05); i += 1
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.32, .36, .42, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .7
for loc, en in (((-3, -5, 5), 420), ((5, -3, 4), 220), ((2, 5, 4), 300)):
    l = bpy.data.lights.new("l", "AREA"); l.energy = en; l.size = 1.5
    o = bpy.data.objects.new("l", l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(((i - 1) * .4, 0, 1)) - o.location).to_track_quat("-Z", "Y").to_euler()
c = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", c); sc.collection.objects.link(co); sc.camera = co
c.type = "ORTHO"; hz = 1.0
if face:
    hz = float(next((a.split("=")[1] for a in sys.argv if a.startswith("--z=")), 1.56))
    c.ortho_scale = max(.42 * i, .42); sc.render.resolution_x = min(560 * i, 1960); sc.render.resolution_y = int(sc.render.resolution_x * .5 / (.42 * i))
else:
    c.ortho_scale = max(1.05 * i, 2.05); sc.render.resolution_x = min(420 * i, 1800); sc.render.resolution_y = int(sc.render.resolution_x * 2.05 / c.ortho_scale)
co.location = ((i - 1) * (.42 if face else 1.05) / 2, -6, hz); co.rotation_euler = (math.pi / 2, 0, 0)
sc.render.engine = "CYCLES"; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.cycles.transparent_max_bounces = 24
sc.view_settings.view_transform = "AgX"
sc.render.filepath = out; bpy.ops.render.render(write_still=True)
