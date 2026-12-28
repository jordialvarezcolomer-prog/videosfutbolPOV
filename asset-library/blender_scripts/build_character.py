"""Generador paramétrico de futbolistas → characters/<id>/<id>.glb

Uso:  python build_character.py [id ...] [--preview]      (requiere `pip install bpy pillow`)
  o:  blender -b -P build_character.py -- [id ...]
Lee characters/<id>/profile.json. Mismo perfil → mismo modelo.
"""
import json, math, struct, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import bpy, bmesh
import numpy as np
from mathutils import Vector
from PIL import Image
import mhdata as mh, kits

CHAR = mh.LIB / "characters"
TMP = Path(tempfile.mkdtemp(prefix="kit_"))
R = mh.REGION

# morph → unidades de expresión de MakeHuman
MORPHS = {
    "blink": {"eye-left-closure": 1, "eye-right-closure": 1},
    "eyesWide": {"eye-left-opened-up": 1, "eye-right-opened-up": 1},
    "squint": {"eye-left-slit": .8, "eye-right-slit": .8},
    "browsUp": {"eyebrows-left-up": 1, "eyebrows-right-up": 1},
    "browsDown": {"eyebrows-left-down": 1, "eyebrows-right-down": 1},
    "mouthOpen": {"mouth-open": 1},
    "smile": {"mouth-corner-puller": 1, "mouth-part-later": .35},
    "effort": {"mouth-retraction": .8, "mouth-parling": .5, "nose-compression": .5, "neck-platysma": .5},
    "pucker": {"mouth-pursing": 1},
}


def shape_points(p, extra=None):
    P = mh.base()[1]["positions"].reshape(-1, 3).astype(np.float32).copy()
    b = p.get("body", {})
    mh.macro(P, **{k: b[k] for k in ("muscle", "weight", "african", "asian", "old") if k in b})
    for k, v in {**b.get("targets", {}), **p.get("face", {})}.items():
        mh.slider(P, k, v)
    eth = "african" if b.get("african", 0) > .5 else "caucasian"
    for k, v in (extra or {}).items():
        mh.add(P, f"expression/units/{eth}/{k}", v)
    return P


# ---------------------------------------------------------------- utilidades de Blender
def material(name, tex=None, rough=.6, alpha=False, normal=None, nstr=1.0, color=(1, 1, 1), spec=.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Specular IOR Level"].default_value = spec
    if tex:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(tex), check_existing=True)
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha:
            nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    if normal:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(normal), check_existing=True)
        t.image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = nstr
        nt.links.new(t.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def save_tex(src, name, size=None, tint=None, fmt="JPEG"):
    im = Image.open(src) if not isinstance(src, Image.Image) else src
    if size and im.width > size:
        im = im.resize((size, size), Image.LANCZOS)
    if tint is not None:
        mode = im.mode
        rgba = np.asarray(im.convert("RGBA")).astype(np.float32)
        lum = rgba[..., :3].mean(2, keepdims=True)
        ref = max(lum[rgba[..., 3] > 128].mean() if (rgba[..., 3] > 128).any() else 128, 1)
        rgba[..., :3] = (np.array(tint, np.float32) * (lum / ref) ** .8).clip(0, 255)
        im = Image.fromarray(rgba.astype(np.uint8)).convert("RGBA" if mode != "RGB" else "RGB")
    out = TMP / f"{name}.{'jpg' if fmt == 'JPEG' else 'png'}"
    im.convert("RGB" if fmt == "JPEG" else "RGBA").save(out, fmt, **({"quality": 90} if fmt == "JPEG" else {}))
    return out


def make_mesh(name, V, faces, uvs, fuv, W, mat, arm, morph=None):
    """W: (n, bones). morph: {nombre: V'}."""
    used = np.unique(np.fromiter((i for f in faces for i in f), int))
    re = -np.ones(len(V), int); re[used] = np.arange(len(used))
    me = bpy.data.meshes.new(name)
    me.from_pydata(V[used].tolist(), [], [tuple(re[list(f)]) for f in faces])
    ul = me.uv_layers.new(name="UVMap")
    flat = np.array([uvs[i] for f in fuv for i in f], np.float32)
    ul.data.foreach_set("uv", flat.ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    me.materials.append(mat); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    assign_weights(ob, W[used])
    if morph:
        ob.shape_key_add(name="Basis", from_mix=False)
        for k, V2 in morph.items():
            if np.abs(V2[used] - V[used]).max() < 2e-4:
                continue
            sk = ob.shape_key_add(name=k, from_mix=False)
            sk.data.foreach_set("co", V2[used].astype(np.float32).ravel()); sk.value = 0
    parent(ob, arm)
    return ob


def assign_weights(ob, W, names=None):
    names = names or [mh.clean(b) for b in BONES]
    for j, n in enumerate(names):
        idx = np.nonzero(W[:, j] > .004)[0]
        if len(idx):
            g = ob.vertex_groups.new(name=n)
            for i in idx.tolist():
                g.add([i], float(W[i, j]), "REPLACE")


def parent(ob, arm):
    ob.parent = arm
    ob.modifiers.new("Armature", "ARMATURE").object = arm


BONES = []


def build_armature(J, hair_bones):
    """Todos los huesos con orientación identidad: los clips son transferibles entre personajes."""
    ad = bpy.data.armatures.new("rig"); arm = bpy.data.objects.new("rig", ad)
    bpy.context.collection.objects.link(arm); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for b, par in mh.skeleton()[0] + hair_bones:
        e = ad.edit_bones.new(mh.clean(b)); e.head = J[b]; e.tail = Vector(J[b]) + Vector((0, .04, 0)); e.roll = 0
        if par:
            e.parent = ad.edit_bones[mh.clean(par)]
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


# ---------------------------------------------------------------- ropa
class Body:
    def __init__(s, V, W, J):
        s.V, s.W, s.J = V, W, J
        a = mh.base()[1]
        s.reg = a["regions"]; s.faces, s.fuv = mh.faces_of(a); s.uv = a["uvs"].reshape(-1, 2)
        F = np.array(s.faces); s.F = F
        n = np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]])
        N = np.zeros_like(V)
        for k in range(4):
            np.add.at(N, F[:, k], n)
        s.N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        e = np.concatenate([F[:, [k, (k + 1) % 4]] for k in range(4)]); s.E = np.concatenate([e, e[:, ::-1]])

    def smooth(s, X, mask, it, lam=.5):
        E = s.E[mask[s.E[:, 0]] & mask[s.E[:, 1]]]
        X = X.copy(); cnt = np.bincount(E[:, 0], minlength=len(X)).astype(np.float32)[:, None]
        ok = cnt[:, 0] > 0
        for _ in range(it):
            S = np.zeros_like(X); np.add.at(S, E[:, 0], X[E[:, 1]])
            X[ok] += lam * (S[ok] / cnt[ok] - X[ok])
        return X

    def shell(s, mask, d, dmin, it):
        X = s.smooth(s.V + s.N * d[:, None], mask, it)
        pen = ((X - s.V) * s.N).sum(1)
        fix = mask & (pen < dmin)
        X[fix] += s.N[fix] * (dmin - pen[fix])[:, None]
        return s.smooth(X, mask, 2, .4)


def cut(ob, planes, subdiv=1, wrinkles=0.0, seed=0):
    """Bisección limpia por planos (punto, normal, filtro) descartando el lado +normal."""
    bm = bmesh.new(); bm.from_mesh(ob.data)
    for co, no, flt in planes:
        geom = bm.faces[:] if flt is None else [f for f in bm.faces if flt(f.calc_center_median())]
        ed = {e for f in geom for e in f.edges}; vs = {v for f in geom for v in f.verts}
        bmesh.ops.bisect_plane(bm, geom=geom + list(ed) + list(vs), plane_co=co, plane_no=no, clear_outer=True, dist=1e-4)
    bm.to_mesh(ob.data); bm.free()
    if subdiv:
        m = ob.modifiers.new("s", "SUBSURF"); m.levels = m.render_levels = subdiv
        bpy.context.view_layer.objects.active = ob
        while ob.modifiers[0].name != "s":
            bpy.ops.object.modifier_move_up(modifier="s")
        bpy.ops.object.modifier_apply(modifier="s")
    if wrinkles:
        from mathutils import noise as nz
        me = ob.data; ns = [v.normal.copy() for v in me.vertices]
        for v, n in zip(me.vertices, ns):
            c = v.co
            q = Vector((c.x * 9 + seed, c.y * 9, c.z * 4.5 + c.x * 3))
            r = 1 - abs(nz.noise(q)) * 2.4
            v.co = c + n * wrinkles * max(r, -.2)
    # dobladillo con grosor
    m = ob.modifiers.new("t", "SOLIDIFY"); m.thickness = .0035; m.offset = -1; m.use_rim_only = True
    bpy.context.view_layer.objects.active = ob
    while ob.modifiers[0].name != "t":
        bpy.ops.object.modifier_move_up(modifier="t")
    bpy.ops.object.modifier_apply(modifier="t")


def cloth_uv(ob, fn):
    me = ob.data; ul = me.uv_layers[0]
    for poly in me.polygons:
        c = poly.center
        for li in poly.loop_indices:
            ul.data[li].uv = fn(me.vertices[me.loops[li].vertex_index].co, c)


def torso_u(co, c, a=.17, b=.12):
    th = math.atan2(co.x / a, -co.y / b)                # 0 = pecho, + = izquierda del jugador
    front = c.y / b < 0 if abs(c.x) < a * 1.5 else c.y < 0
    if not front:
        th = th - math.pi if th > 0 else th + math.pi   # 0 = espalda
        u = .75 + th / (2 * math.pi)
        lo, hi = .5, 1
    else:
        u = .25 + th / (2 * math.pi); lo, hi = 0, .5
    return min(max(u, lo), hi)


def build_jersey(B, mat, arm, p):
    J = B.J
    mask = np.isin(B.reg, [R["torso"], R["hips"], R["upperarm"], R["neck"], R["forearm"], R["thigh"]]) & (np.arange(len(B.V)) < mh.N_BODY)
    zc, zn = J["upperleg01.L"][2], J["neck01"][2]
    d = np.full(len(B.V), .013, np.float32)
    d += .012 * np.clip((zn - .25 - B.V[:, 2]) / .25, 0, 1) + .012 * B.W[:, [BONES.index("upperarm01.L"), BONES.index("upperarm01.R")]].sum(1)
    X = B.shell(mask, d, .009, 14)
    # caída: por debajo del pecho la tela no vuelve a entrar en la cintura
    torso = mask & ~np.isin(B.reg, [R["upperarm"], R["forearm"]])
    zchest = zn - .22
    ref = torso & (np.abs(X[:, 2] - zchest) < .03) & (np.abs(X[:, 0]) < .3)
    cy = (X[ref, 1].min() + X[ref, 1].max()) / 2
    ax, by = np.abs(X[ref, 0]).max() * .97, (X[ref, 1].max() - X[ref, 1].min()) / 2 * .97
    low = torso & (X[:, 2] < zchest)
    rr = np.sqrt((X[low, 0] / ax) ** 2 + ((X[low, 1] - cy) / by) ** 2)
    k = np.clip((zchest - X[low, 2]) / .12, 0, 1)
    f = 1 + k * (np.maximum(1 / np.maximum(rr, .3), 1) - 1) * .85
    X[low, 0] *= f; X[low, 1] = cy + (X[low, 1] - cy) * f
    W = B.W.copy(); r = BONES.index("root")                # el faldón sigue más a la cadera que a los muslos
    for l in ("upperleg01.L", "upperleg01.R"):
        i = BONES.index(l); W[:, r] += W[:, i] * .72; W[:, i] *= .28
    fs = [i for i, fa in enumerate(B.faces) if mask[list(fa)].all()]
    ob = make_mesh("jersey", X, [B.faces[i] for i in fs], B.uv, [B.fuv[i] for i in fs], W, mat, arm)
    planes = [((0, 0, zc - .055), (0, 0, -1), lambda c: abs(c.x) < .3)]
    arms = {}
    for s, sg in (("L", 1), ("R", -1)):
        a, b = Vector(J[f"upperarm01.{s}"]), Vector(J[f"lowerarm01.{s}"])
        no = (b - a).normalized(); arms[sg] = (a, no, (b - a).length)
        planes.append((a + (b - a) * .80, no, lambda c, sg=sg: c.x * sg > .2))
    nb = Vector(J["neck01"])
    planes.append((nb + Vector((0, -.045, .000)), Vector((0, -.50, .87)).normalized(), lambda c: abs(c.x) < .14))
    cut(ob, planes, 1, .0045, p["number"] or 0)
    ztop, zbot = zn + .02, zc - .055

    def uv(co, c):
        for sg, (a, no, L) in arms.items():
            t = (c - a).dot(no) / L
            if c.x * sg > 0 and t > .16 and ((c - a) - no * (c - a).dot(no)).length < .125 and abs(c.x) > abs(a.x) * .98:
                q = co - a; t = q.dot(no) / L; q = q - no * q.dot(no)
                side = Vector((0, 0, 1)).cross(no).normalized(); up = no.cross(side)
                ang = math.atan2(q.dot(side), q.dot(up)) / (2 * math.pi) + .5
                return ((0 if sg > 0 else .5) + ang * .5, .25 - .25 * min(max((t - .1) / .70, 0), 1))
        u = torso_u(co, c)
        k = min(max((co.z - (zn - .20)) / .10, 0), 1)       # hombros: proyección plana, franjas verticales
        u = u * (1 - k) + ((.25 + co.x / 1.07) if u <= .5 and c.y < .02 else (.75 - co.x / 1.07)) * k
        return (u, 1 - .75 * min(max((ztop - co.z) / (ztop - zbot), 0), 1))
    cloth_uv(ob, uv)
    return ob


def build_sleeves(B, mat, arm):
    """Manga larga: del borde de la manga corta a la muñeca, algo holgada y recogida en el puño."""
    J = B.J; mask = np.isin(B.reg, [R["upperarm"], R["forearm"], R["hand"]]) & (np.arange(len(B.V)) < mh.N_BODY); d = np.full(len(B.V), .013, np.float32); ax = {}
    for s, sg in (("L", 1), ("R", -1)):
        a, b, w = (np.array(J[f"{k}.{s}"]) for k in ("upperarm01", "lowerarm01", "wrist")); ax[sg] = (Vector(a), Vector(b), Vector(w)); q = B.V[:, 0] * sg > 0; t = ((B.V - b) @ (w - b)) / ((w - b) @ (w - b)); d[q] = np.where(t[q] > 0, .014 - .007 * np.clip(t[q], 0, 1) ** 2, .015)
    X = B.shell(mask, d, .005, 5); fs = [i for i, fa in enumerate(B.faces) if mask[list(fa)].all()]; ob = make_mesh("sleeves", X, [B.faces[i] for i in fs], B.uv, [B.fuv[i] for i in fs], B.W, mat, arm); planes = []
    for sg, (a, b, w) in ax.items(): planes += [(a + (b - a) * .60, -(b - a).normalized(), lambda c, sg=sg: c.x * sg > 0), (b + (w - b) * .95, (w - b).normalized(), lambda c, sg=sg: c.x * sg > 0)]
    cut(ob, planes, 1, .004, 5)

    def uv(co, c):
        a, b, w = ax[1 if c.x > 0 else -1]; no = (b - a).normalized() if (c - b).dot(w - b) < 0 else (w - b).normalized(); side = Vector((0, 0, 1)).cross(no).normalized(); up = no.cross(side); L = (b - a).length + (w - b).length
        g = lambda q: math.atan2((q - b).dot(side), (q - b).dot(up)) / (2 * math.pi) + .5
        s_ = (co - a).dot((b - a).normalized()) if (c - b).dot(w - b) < 0 else (b - a).length + (co - b).dot((w - b).normalized()); return (g(co) + round(g(c) - g(co)), 1 - min(max(s_ / L, 0), 1))
    cloth_uv(ob, uv); return ob


def build_shorts(B, mat, arm):
    J = B.J
    mask = np.isin(B.reg, [R["torso"], R["hips"], R["thigh"], R["shin"]]) & (np.arange(len(B.V)) < mh.N_BODY)
    zhip, zk = J["upperleg01.L"][2], J["lowerleg01.L"][2]
    t = np.clip((zhip - B.V[:, 2]) / (zhip - zk), 0, 1)
    X = B.shell(mask, .009 + .034 * t, .007, 10)
    fs = [i for i, fa in enumerate(B.faces) if mask[list(fa)].all()]
    ob = make_mesh("shorts", X, [B.faces[i] for i in fs], B.uv, [B.fuv[i] for i in fs], B.W, mat, arm)
    zbot = zk + (zhip - zk) * .24
    cut(ob, [((0, 0, zbot), (0, 0, -1), None), ((0, 0, zhip + .10), (0, 0, 1), None)], 1, .005, 3)
    cloth_uv(ob, lambda co, c: (torso_u(co, c), min(max((co.z - zbot) / (zhip + .1 - zbot), 0), 1)))
    return ob


def build_socks(B, mat, arm):
    J = B.J
    mask = np.isin(B.reg, [R["shin"], R["foot"], R["thigh"]]) & (np.arange(len(B.V)) < mh.N_BODY)
    zk, za = J["lowerleg01.L"][2], J["foot.L"][2]
    front = np.clip(-B.N[:, 1], 0, 1)
    mid = np.exp(-((B.V[:, 2] - (za + (zk - za) * .55)) / .09) ** 2)
    X = B.shell(mask, .008 + .006 * front * mid, .003, 2)      # espinillera
    fs = [i for i, fa in enumerate(B.faces) if mask[list(fa)].all()]
    ob = make_mesh("socks", X, [B.faces[i] for i in fs], B.uv, [B.fuv[i] for i in fs], B.W, mat, arm)
    ztop, zb = zk - .045, za - .02
    cut(ob, [((0, 0, ztop), (0, 0, 1), None), ((0, 0, zb), (0, 0, -1), None)], 0)
    ang = lambda q, c: math.atan2(q.y, q.x - math.copysign(.1, c.x)) / (2 * math.pi)
    # respecto al centro de la cara: ninguna cara cruza el salto 1→0 (dejaba una costura borrosa)
    cloth_uv(ob, lambda co, c: (ang(co, c) + round(ang(c, c) - ang(co, c)), (co.z - zb) / (ztop - zb)))
    return ob


def build_boots(B, mat, arm):
    """Bota por secciones: anillo = envolvente del pie en cada corte a lo largo de su eje, más tacos."""
    J = B.J; verts, faces, uvs, fuv, wts = [], [], [], [], []
    NS, NR = 22, 24
    ff, tt = {}, {}
    for s, sg in (("L", 1), ("R", -1)):
        ank = J[f"foot.{s}"]
        m = (B.reg == R["foot"]) & (B.V[:, 0] * sg > 0) & (np.arange(len(B.V)) < mh.N_BODY)
        P = B.V[m]; c = P[:, :2].mean(0)
        ev, U = np.linalg.eigh(np.cov((P[:, :2] - c).T)); ax = U[:, 1] * (-1 if U[1, 1] > 0 else 1)   # hacia la puntera
        sd = np.array([-ax[1], ax[0]])
        l = (P[:, :2] - c) @ ax; q = (P[:, :2] - c) @ sd; z = P[:, 2]
        l0, l1 = l.min() - .006, l.max() + .010; start = len(verts)
        lank = (ank[:2] - c) @ ax; lball = (J[f"toe2-1.{s}"][:2] - c) @ ax
        for i in range(NS):
            t = i / (NS - 1); te = .5 - .5 * math.cos(math.pi * t); L = l0 + (l1 - l0) * te
            sel = np.abs(l - L) < .014
            if not sel.any():
                sel = np.abs(l - L) <= np.abs(l - L).min() + .012
            qa, qb = q[sel].min() - .004, q[sel].max() + .004
            top = min(z[sel].max() + .005, ank[2] + .012)
            end = min(1, math.sin(math.pi * min(max(te, .0), 1)) ** .5 * 1.9 + .12)
            qc, hw = (qa + qb) / 2, (qb - qa) / 2 * end; zb = .012; hh = max((top - zb) * (.55 + .45 * end), .02)
            for k in range(NR):
                a = 2 * math.pi * k / NR - math.pi / 2          # k=0 → suela
                ca, sa = math.cos(a), math.sin(a)
                e = .55 if sa < 0 else .82
                X = math.copysign(abs(ca) ** e, ca) * hw * (1 if sa < 0 else 1 - .12 * sa); Z = math.copysign(abs(sa) ** e, sa)
                Zz = zb + (Z + 1) / 2 * hh
                xy = c + ax * L + sd * (qc + X)
                verts.append((xy[0], xy[1], Zz)); uvs.append((te, k / NR))
                w = np.zeros(len(BONES), np.float32); f = np.clip((L - lball + .02) / .04, 0, 1)
                w[BONES.index(f"toe2-1.{s}")] = f; w[BONES.index(f"foot.{s}")] = 1 - f; wts.append(w)
        for i in range(NS - 1):
            for k in range(NR):
                k2 = (k + 1) % NR; f = (start + i * NR + k, start + (i + 1) * NR + k, start + (i + 1) * NR + k2, start + i * NR + k2)
                faces.append(f)
                te = lambda i_: .5 - .5 * math.cos(math.pi * i_ / (NS - 1))
                n = len(uvs)
                uvs += [(te(i), k / NR), (te(i + 1), k / NR), (te(i + 1), (k + 1) / NR), (te(i), (k + 1) / NR)]
                fuv.append((n, n + 1, n + 2, n + 3))
        for i0 in (0, NS - 1):
            ring = [start + i0 * NR + k for k in range(NR)]
            f = tuple(ring if i0 == 0 else ring[::-1]); faces.append(f); n = len(uvs); uvs += [(0 if i0 == 0 else 1, .5)] * NR; fuv.append(tuple(range(n, n + NR)))
        for u_, v_ in ((.10, -.55), (.10, .55), (.24, -.5), (.24, .5), (.60, -.7), (.60, .7), (.74, -.65), (.74, .65), (.72, 0), (.87, 0)):
            L = l0 + (l1 - l0) * u_; sel = np.abs(l - L) < .016
            qa, qb = q[sel].min(), q[sel].max(); b0 = c + ax * L + sd * ((qa + qb) / 2 + (qb - qa) / 2 * v_ * .9)
            n0 = len(verts)
            for zz, r_ in ((.016, .0065), (.000, .0045)):
                for k in range(6):
                    a = k * math.pi / 3; verts.append((b0[0] + r_ * math.cos(a), b0[1] + r_ * math.sin(a), zz))
                    w = np.zeros(len(BONES), np.float32); w[BONES.index(f"toe2-1.{s}" if L > lball else f"foot.{s}")] = 1; wts.append(w)
            n = len(uvs); uvs.append((.5, .02))
            for k in range(6):
                faces.append((n0 + k, n0 + 6 + k, n0 + 6 + (k + 1) % 6, n0 + (k + 1) % 6)); fuv.append((n,) * 4)
            faces.append(tuple(n0 + 6 + k for k in range(6))); fuv.append((n,) * 6)
    ob = make_mesh("boots", np.array(verts, np.float32), faces, uvs, fuv, np.array(wts), mat, arm)
    bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(ob.data); bm.free()
    return ob


def build_armband(B, arm, color):
    a, b = B.J["upperarm01.L"], B.J["lowerarm01.L"]
    L = b - a; ln = np.linalg.norm(L); d = L / ln
    s = np.cross(d, [0, 1, 0]); s /= np.linalg.norm(s); u = np.cross(s, d)
    sel = (B.reg == R["upperarm"]) & (B.V[:, 0] > 0)
    q = B.V[sel] - a; t = q @ d / ln; r = np.linalg.norm(q - np.outer(q @ d, d), axis=1)
    rad = np.percentile(r[(t > .55) & (t < .8)], 90) + .028
    V, F, UV, FU, W = [], [], [(0, 0)], [], []
    for t in (.56, .74):
        for k in range(24):
            an = 2 * math.pi * k / 24; V.append(a + L * t + (s * math.cos(an) + u * math.sin(an)) * rad)
            w = np.zeros(len(BONES)); w[BONES.index("upperarm01.L")] = 1; W.append(w)
    for k in range(24):
        F.append((k, (k + 1) % 24, 24 + (k + 1) % 24, 24 + k)); FU.append((0,) * 4)
    return make_mesh("armband", np.array(V, np.float32), F, UV, FU, np.array(W), material("armband", color=color, rough=.8), arm)


# ---------------------------------------------------------------- montaje
def build(pid):
    global BONES
    p = json.loads((CHAR / pid / "profile.json").read_text())
    p.setdefault("number", None)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    hero = p.get("lod", "standard") == "hero"
    P = shape_points(p)
    foot = P[:mh.N_BODY, 1].min(); H = P[:mh.N_BODY, 1].max() - foot
    lift = .012                                             # suela + tacos
    scale = (p["height_cm"] / 100 - lift) / H
    conv = lambda X: mh.to_blender(X, scale, foot) + np.array([0, 0, lift], np.float32)
    J = {k: conv(v[None])[0] for k, v in mh.joints(P).items()}
    skel, W0 = mh.skeleton(); BONES = [b for b, _ in skel]
    V = conv(P)
    hair_id = p["hair"].get("style"); long = p["hair"].get("long", False)
    hair_bones = []
    if long:
        h = J["head"]
        for n, off in (("hair_B1", (0, .085, .02)), ("hair_L1", (.075, .02, .02)), ("hair_R1", (-.075, .02, .02))):
            J[n] = h + np.array(off, np.float32); J[n[:-1] + "2"] = J[n] + np.array([0, .01, -.075], np.float32)
            hair_bones += [(n, "head"), (n[:-1] + "2", n)]
    arm = build_armature(J, hair_bones)
    B = Body(V, W0, J)
    MV = {k: conv(shape_points(p, u)) for k, u in MORPHS.items()}

    sk = p["skin"]
    skin_img = np.asarray(Image.open(mh.SRC / "textures" / sk["texture"]).convert("RGB")).astype(np.float32)
    skin_img = Image.fromarray((skin_img * np.array(sk.get("tint", [1, 1, 1]))).clip(0, 255).astype(np.uint8))
    skin = material("skin", save_tex(skin_img, "skin", 2048 if hero else 1024), rough=.52, spec=.35)

    # cabeza + cuello (con morphs) y brazos/rodillas; lo cubierto por ropa no se genera
    a, b = J["neck01"], J["upperarm01.L"]
    mz = V[:, 2]
    head = np.isin(B.reg, [R["head"], R["neck"]]) | ((B.reg == R["torso"]) & (mz > a[2] - .075) & (np.abs(V[:, 0]) < .125))
    body_i = np.arange(len(V)) < mh.N_BODY
    f_head = [i for i, f in enumerate(B.faces) if head[list(f)].all()]
    make_mesh("head", V, [B.faces[i] for i in f_head], B.uv, [B.fuv[i] for i in f_head], W0, skin, arm, MV)
    keep = np.isin(B.reg, [R["forearm"]]) & body_i
    for s, sg in (("L", 1), ("R", -1)):
        A, L = J[f"upperarm01.{s}"], J[f"lowerarm01.{s}"] - J[f"upperarm01.{s}"]
        keep |= (B.reg == R["upperarm"]) & (V[:, 0] * sg > 0) & (((V - A) @ L) / (L @ L) > .45)
        if p.get("long_sleeves"):                          # el brazo va cubierto: solo queda piel junto a la muñeca
            Q = J[f"wrist.{s}"] - J[f"lowerarm01.{s}"]; keep &= ~((V[:, 0] * sg > 0) & np.isin(B.reg, [R["upperarm"], R["forearm"]]) & (((V - J[f"lowerarm01.{s}"]) @ Q) / (Q @ Q) < .86))
        K, Hh = J[f"lowerleg01.{s}"][2], J[f"upperleg01.{s}"][2]
        keep |= np.isin(B.reg, [R["thigh"], R["shin"]]) & (V[:, 0] * sg > 0) & (mz > K - .058) & (mz < K + (Hh - K) * .5)
    hand = B.reg == R["hand"]; gk = p.get("gloves")
    f_b = [i for i, f in enumerate(B.faces) if (keep | hand)[list(f)].all() and not (gk and hand[list(f)].all())]
    make_mesh("limbs", V, [B.faces[i] for i in f_b], B.uv, [B.fuv[i] for i in f_b], W0, skin, arm)
    if gk:
        gm = hand | ((B.reg == R["forearm"]) & (np.minimum(np.linalg.norm(V - J["wrist.L"], axis=1), np.linalg.norm(V - J["wrist.R"], axis=1)) < .06))
        X = B.shell(gm, np.full(len(V), .008, np.float32), .005, 2)
        fg = [i for i, f in enumerate(B.faces) if gm[list(f)].all()]
        make_mesh("gloves", X, [B.faces[i] for i in fg], B.uv, [B.fuv[i] for i in fg], W0, material("gloves", color=[c / 255 for c in gk], rough=.85), arm)

    # accesorios faciales: se reajustan a cada morph
    def proxy(name, file, mat, hairweights=False, morph=True, lift_=0):
        meta, d = mh.read_pack(mh.SRC / "proxies" / f"{file}.pack")
        if hairweights is not None and p["hair"].get("tight") and name == "hair":     # pelo rapado: pegado al cráneo
            d = {**d, "offsets": d["offsets"] * p["hair"]["tight"]}
        X = conv(mh.fit_proxy(meta, d, P))
        if name == "hair" and p["hair"].get("length", 1) != 1:        # acorta la melena por debajo de la oreja
            top = X[:, 2].max(); z0 = top - .12; lo = X[:, 2] < z0; c = J["head"][:2] + np.array([0, .012])
            ang = np.degrees(np.abs(np.arctan2(X[:, 0] - c[0], -(X[:, 1] - c[1]))))        # 0 = frente, 180 = nuca
            want = top - np.interp(ang, [35, 60, 90, 120, 180], [.13, .17, .225, .262, .285])        # largo por ángulo: tapa la oreja y acaba en la nuca
            have = np.array([X[np.abs(ang - a) < 14, 2].min() for a in ang])
            k = np.where(have < z0 - .01, (z0 - want) / np.maximum(z0 - have, .01), 1)
            G = np.exp(-((ang[:, None] - ang[None, :]) / 16) ** 2 / 2); k = (G * np.clip(k, .2, 3)).sum(1) / G.sum(1)        # sin saltos de largo entre mechones vecinos
            X[lo, 2] = z0 - (z0 - X[lo, 2]) * k[lo]
            v = X[lo, :2] - c; r = np.linalg.norm(v, axis=1); t = np.clip((z0 - X[lo, 2]) / .13, 0, 1)
            X[lo, :2] = c + v * (np.clip(r, .080 + .004 * t, .116 - .012 * t) / np.maximum(r, 1e-6))[:, None]        # ni dentro de la cabeza ni separado de ella
        fs, fu = mh.faces_of(d)
        r, w = d["refs"].reshape(-1, 3), np.abs(d["weights"].reshape(-1, 3)); w = w / np.maximum(w.sum(1, keepdims=True), 1e-6)
        Wp = (W0[r] * w[..., None]).sum(1)
        if hairweights:
            Wp = np.zeros((len(X), len(BONES) + len(hair_bones)), np.float32); hi = BONES.index("head")
            hz = J["head"][2]; t = np.clip((hz + .035 - X[:, 2]) / .15, 0, 1)
            back = np.clip((X[:, 1] - J["head"][1] + .01) / .10, 0, 1); side = X[:, 0] > 0
            Wp[:, hi] = 1 - t
            for n, m in (("hair_B", back), ("hair_L", (1 - back) * side), ("hair_R", (1 - back) * ~side)):
                n1, n2 = [len(BONES) + [b for b, _ in hair_bones].index(n + k) for k in "12"]
                s2 = np.clip((t - .45) / .55, 0, 1); Wp[:, n1] = t * m * (1 - s2); Wp[:, n2] = t * m * s2
        mv = None
        if morph:
            mv = {k: conv(mh.fit_proxy(meta, d, shape_points_cache[k])) for k in MORPHS}
        old = list(BONES)
        if hairweights:
            BONES.extend(b for b, _ in hair_bones)
        ob = make_mesh(name, X, fs, d["uvs"].reshape(-1, 2), fu, Wp, mat, arm, mv)
        BONES[:] = old
        return ob
    shape_points_cache = {k: shape_points(p, u) for k, u in MORPHS.items()}
    T = mh.SRC / "textures"
    proxy("eyes", "eyes_high-poly", material("eyes", save_tex(T / f"eyes_{p['eyes']}.png", "eyes", 512, fmt="PNG"), rough=.12, alpha=True), morph=False)
    proxy("teeth", "teeth_teeth_base", material("teeth", save_tex(T / "teeth_teeth_base.png", "teeth", 512, fmt="PNG"), rough=.3, alpha=True))
    proxy("lashes", "eyelashes_eyelashes01", material("lashes_mask", save_tex(T / "eyelashes_eyelashes01.png", "lash", 512, fmt="PNG"), alpha=True, rough=.9))
    hc = p["hair"].get("color", [60, 42, 30])
    bc = p["hair"].get("brow_color", [int(c * .8) for c in hc])
    proxy("brows", f"eyebrows_{p['brows']}", material("brows_mask", save_tex(T / f"eyebrows_{p['brows']}.png", "brow", 512, tint=bc, fmt="PNG"), alpha=True, rough=.9))
    if hair_id:
        f = next(T.glob(f"hair_{hair_id}.*"))
        hs = 2048 if hero else 1024
        proxy("hair", f"hair_{hair_id}", material("hair_mask", save_tex(f, "hair", hs, tint=hc, fmt="PNG"), alpha=True, rough=.55, spec=.35), hairweights=long, morph=False)

    team = p["kit"]
    nrm = save_tex(kits.cloth_normal(), "folds", 1024 if hero else 512)
    js = 2048 if hero else 1024
    build_jersey(B, material("jersey", save_tex(kits.jersey(team, p["number"], p.get("shirt_name"), hem=not p.get("long_sleeves")), "jersey", js), rough=.78, normal=nrm, nstr=.8, spec=.25), arm, p)
    if p.get("long_sleeves"): build_sleeves(B, material("sleeves", save_tex(kits.sleeves(team), "sleeves", 1024), rough=.78, normal=nrm, nstr=.8, spec=.25), arm)
    build_shorts(B, material("shorts", save_tex(kits.shorts(team, p["number"]), "shorts", 1024 if hero else 512), rough=.75, normal=nrm, nstr=.8, spec=.25), arm)
    build_socks(B, material("socks", save_tex(kits.socks(team), "socks"), rough=.9, spec=.2), arm)
    bt = p.get("boots", {"main": [30, 30, 32], "accent": [235, 235, 235]})
    build_boots(B, material("boots", save_tex(kits.boots(tuple(bt["main"]), tuple(bt["accent"])), "boots"), rough=.35), arm)
    if p.get("captain"):
        build_armband(B, arm, (.9, .75, .05))

    out = CHAR / pid / f"{Path(pid).name}.glb"
    bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", export_yup=True, export_animations=False,
                              export_morph=True, export_morph_normal=False, export_skins=True, export_apply=False,
                              export_image_format="AUTO", export_def_bones=False)
    stats = patch_glb(out)
    p["generated"] = dict(glb=out.name, **stats, rest_joints_m={mh.clean(k): [round(float(x), 4) for x in (v[0], v[2], -v[1])] for k, v in J.items()},
                          morph_targets=list(MORPHS), hair_bones=[b for b, _ in hair_bones])
    (CHAR / pid / "profile.json").write_text(json.dumps(p, indent=2, ensure_ascii=False) + "\n")
    print("OK", pid, stats, flush=True)
    return out


def patch_glb(path):
    """Fija alphaMode según el sufijo del material y devuelve estadísticas."""
    b = path.read_bytes(); n = struct.unpack_from("<I", b, 12)[0]
    g = json.loads(b[20:20 + n]); rest = b[20 + n:]
    for m in g.get("materials", []):
        if m["name"].endswith("_mask"):
            m.update(alphaMode="MASK", alphaCutoff=.42, doubleSided=True)
        elif m["name"] in ("jersey", "shorts", "armband"):
            m.update(alphaMode="OPAQUE", doubleSided=True)
        elif m["name"] == "eyes":
            m["alphaMode"] = "BLEND"
        else:
            m["alphaMode"] = "OPAQUE"
        m.pop("alphaCutoff", None) if m["alphaMode"] != "MASK" else None
    tris = sum(g["accessors"][pr["indices"]]["count"] // 3 for me in g["meshes"] for pr in me["primitives"])
    j = json.dumps(g, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 20 + len(j) + len(rest)) + struct.pack("<I4s", len(j), b"JSON") + j + rest)
    return dict(triangles=tris, bytes=path.stat().st_size, joints=len(g["skins"][0]["joints"]))


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    for pid in argv or sorted(str(d.parent.relative_to(CHAR)) for d in CHAR.rglob("profile.json")):
        build(pid)
