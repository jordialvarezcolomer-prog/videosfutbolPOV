"""Objetos → props/*.glb : balón, bota suelta, botella, banderín de juez de línea, silbato."""
import math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import bpy, bmesh
import numpy as np
from PIL import Image
import build_character as bc, mhdata as mh
OUT = mh.LIB / "props"


def ball_texture(w=2048):
    """Balón blanco de la 2006-07: anillos elípticos azul/negro y costuras de 32 paneles (sin logotipos)."""
    h = w // 2; u = (np.arange(w) + .5) / w * 2 * math.pi; v = (np.arange(h) + .5) / h * math.pi
    U, V = np.meshgrid(u, v); D = np.dstack([np.sin(V) * np.cos(U), np.sin(V) * np.sin(U), np.cos(V)]).reshape(-1, 3)
    f = (1 + 5 ** .5) / 2; ico = np.array([(0, a, b * f) for a in (-1, 1) for b in (-1, 1)] + [(a, b * f, 0) for a in (-1, 1) for b in (-1, 1)] + [(b * f, 0, a) for a in (-1, 1) for b in (-1, 1)], float); ico /= np.linalg.norm(ico[0])
    dod = np.array([(a, b, c) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)] + [(0, a / f, b * f) for a in (-1, 1) for b in (-1, 1)] + [(a / f, b * f, 0) for a in (-1, 1) for b in (-1, 1)] + [(b * f, 0, a / f) for a in (-1, 1) for b in (-1, 1)], float); dod /= np.linalg.norm(dod[0])
    s = np.sort(np.concatenate([D @ ico.T + .0185, D @ dod.T], axis=1), axis=1); seam = np.clip((s[:, -1] - s[:, -2]) / .010, 0, 1)
    c = np.ones((len(D), 3), np.float32) * (238, 240, 242)
    for i, p in enumerate(ico[::1]):                      # elipses alrededor de los pentágonos
        if p[2] < -1e-6 or (abs(p[2]) < 1e-6 and p[1] < 0): p = p
        a = np.cross(p, [.3, .5, .8]); a /= np.linalg.norm(a); b = np.cross(p, a); r = np.sqrt((D @ a / .40) ** 2 + (D @ b / .27) ** 2); fr = D @ p > 0
        c[fr & (r > .80) & (r < 1)] = (24, 62, 150) if i % 2 else (28, 28, 32)
        c[fr & (r > .62) & (r < .68)] = (226, 170, 36)
    c *= (.45 + .55 * seam)[:, None]
    return Image.fromarray(c.reshape(h, w, 3).clip(0, 255).astype(np.uint8)), (seam ** .5).reshape(h, w)


def export(name):
    bpy.ops.export_scene.gltf(filepath=str(OUT / f"{name}.glb"), export_format="GLB", export_yup=True, export_animations=False, export_apply=True)


def fresh(): bpy.ops.wm.read_factory_settings(use_empty=True)


def main():
    OUT.mkdir(exist_ok=True); fresh(); im, seam = ball_texture()
    gy, gx = np.gradient(seam * 10); N = np.dstack([-gx, gy, np.ones_like(gx)]); N /= np.linalg.norm(N, axis=2, keepdims=True)
    t = bc.save_tex(im, "ball"); n = bc.save_tex(Image.fromarray(((N * .5 + .5) * 255).astype(np.uint8)), "balln")
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=.11); o = bpy.context.object; o.name = "ball"; o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); o.data.materials.append(bc.material("ball", t, rough=.32, normal=n, nstr=.7)); export("ball_t90_aerow2_0607")
    # bota: se recorta de Messi
    fresh(); bpy.ops.import_scene.gltf(filepath=str(bc.CHAR / "messi_2007/messi_2007.glb")); b = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("boots"))
    b.modifiers.clear(); mw = b.matrix_world.copy(); b.parent = None; b.matrix_world = mw; b.vertex_groups.clear()
    for o in list(bpy.data.objects):
        if o != b: bpy.data.objects.remove(o)
    bm = bmesh.new(); bm.from_mesh(b.data); bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x < 0], context="VERTS"); cx = sum(v.co.x for v in bm.verts) / len(bm.verts)
    for v in bm.verts: v.co.x -= cx
    bm.to_mesh(b.data); bm.free(); export("boot_f50_tunit_2007_left")
    fresh(); bpy.ops.mesh.primitive_cylinder_add(radius=.036, depth=.19, vertices=24, location=(0, 0, .095)); bpy.context.object.data.materials.append(bc.material("bottle", color=(.75, .85, .95), rough=.15))
    bpy.ops.mesh.primitive_cone_add(radius1=.036, radius2=.014, depth=.03, vertices=24, location=(0, 0, .205)); bpy.context.object.data.materials.append(bc.material("cap", color=(.1, .2, .7), rough=.4)); export("water_bottle")
    fresh(); bpy.ops.mesh.primitive_cylinder_add(radius=.009, depth=.55, vertices=10, location=(0, 0, .2)); bpy.context.object.data.materials.append(bc.material("pole", color=(.1, .1, .1), rough=.5))
    V, F = [], []
    for i in range(9):
        for z in (0, 1): V.append((i * .045, .02 * math.sin(i * .9), .16 + z * .31))
    F = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(8)]; me = bpy.data.meshes.new("f"); me.from_pydata(V, [], F); o = bpy.data.objects.new("flag", me); bpy.context.collection.objects.link(o); me.materials.append(bc.material("flag", color=(.95, .75, .05), rough=.8)); export("assistant_flag")
    print("OK props", [p.name for p in OUT.glob("*.glb")])


if __name__ == "__main__":
    main()
