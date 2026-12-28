"""Biblioteca de movimiento → animations/football_core.glb (+ clips.json)

Los clips se definen con ángulos anatómicos y se convierten a rotaciones locales. Como todos los huesos
tienen orientación de reposo identidad, un mismo clip sirve para cualquier personaje de la biblioteca.
La altura de la pelvis se resuelve en cada fotograma para que el pie de apoyo toque el césped.
"""
import json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
import mhdata as mh
import build_character as bc

FPS = 60
REF = "messi_2007"
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
rot = lambda ax, deg: Quaternion(ax, math.radians(deg))


def spline(keys, period=None):
    """Interpolación Catmull-Rom monótona en [(t, valor)]."""
    k = sorted(keys)
    if period:
        k = [(t - period, v) for t, v in k[-3:]] + k + [(t + period, v) for t, v in k[:3]]
    T = np.array([a for a, _ in k], float); V = np.array([b for _, b in k], float)
    M = np.zeros_like(V)
    if len(k) > 2:
        d = np.diff(V) / np.diff(T)
        M[1:-1] = np.where(d[:-1] * d[1:] <= 0, 0, 2 * d[:-1] * d[1:] / np.where(np.abs(d[:-1] + d[1:]) < 1e-9, 1, d[:-1] + d[1:]))

    def f(t):
        if period:
            t %= period
        t = min(max(t, T[0]), T[-1]); i = min(np.searchsorted(T, t, "right") - 1, len(T) - 2); i = max(i, 0)
        h = T[i + 1] - T[i]; u = (t - T[i]) / h
        return float((2 * u**3 - 3 * u**2 + 1) * V[i] + (u**3 - 2 * u**2 + u) * h * M[i] + (3 * u**2 - 2 * u**3) * V[i + 1] + (u**3 - u**2) * h * M[i + 1])
    return f


class Rig:
    def __init__(s, joints):
        s.J = {k: Vector((v[0], -v[2], v[1])) for k, v in joints.items()}        # glTF → Blender
        s.bones = [(mh.clean(b), mh.clean(p) if p else None) for b, p in mh.skeleton()[0]]
        d = lambda a, b: (s.J[b] - s.J[a]).normalized()
        s.A = {}
        for sd in "LR":
            for seg in (("upperarm01", "lowerarm01"), ("lowerarm01", "wrist"), ("upperleg01", "lowerleg01"), ("lowerleg01", "foot")):
                s.A[f"{seg[0]}_{sd}"] = d(f"{seg[0]}_{sd}", f"{seg[1]}_{sd}").rotation_difference(-Z)
            s.A[f"lowerarm02_{sd}"] = s.A[f"lowerarm01_{sd}"]; s.A[f"wrist_{sd}"] = s.A[f"lowerarm01_{sd}"]
        # los pies de reposo apuntan algo hacia fuera: se corrigen a -Y
        for sd in "LR":
            v = s.J[f"toe2_1_{sd}"] - s.J[f"foot_{sd}"]; v.z = 0
            s.A[f"foot_{sd}"] = v.normalized().rotation_difference(-Y); s.A[f"toe2_1_{sd}"] = s.A[f"foot_{sd}"]
        s.legdrop = s.J["root"].z

    def solve(s, p):
        """p: ángulos en grados → {hueso: quat local}, altura de la raíz, puntos en espacio mundo."""
        g = lambda k: p.get(k, 0.0)
        S = {}
        S["root"] = rot(Z, g("yaw")) @ rot(X, g("pitch")) @ rot(Y, g("roll"))
        for b, f in (("spine04", .3), ("spine02", .4), ("spine01", .3)):
            S[b] = rot(Z, g("sp_yaw") * f) @ rot(X, g("sp_pitch") * f) @ rot(Y, g("sp_roll") * f)
        S["neck01"] = rot(Z, g("hd_yaw") * .4) @ rot(X, g("hd_pitch") * .4) @ rot(Y, g("hd_roll") * .4)
        S["head"] = rot(Z, g("hd_yaw") * .6) @ rot(X, g("hd_pitch") * .6) @ rot(Y, g("hd_roll") * .6)
        for sd, m in (("L", 1), ("R", -1)):
            S[f"clavicle_{sd}"] = rot(Y, -m * g(f"shrug{sd}")) @ rot(Z, -m * g(f"cl{sd}"))
            S[f"upperarm01_{sd}"] = rot(X, -g(f"sh{sd}")) @ rot(Y, -m * (9 + g(f"sa{sd}"))) @ rot(Z, m * g(f"sr{sd}"))
            S[f"lowerarm01_{sd}"] = rot(X, -8 - g(f"el{sd}")); S[f"lowerarm02_{sd}"] = rot(Z, m * (35 + g(f"tw{sd}")))
            S[f"wrist_{sd}"] = rot(X, -g(f"wr{sd}"))
            S[f"upperleg01_{sd}"] = rot(X, -g(f"hip{sd}")) @ rot(Y, -m * g(f"ab{sd}")) @ rot(Z, m * g(f"hr{sd}"))
            S[f"lowerleg01_{sd}"] = rot(X, g(f"kn{sd}")); S[f"foot_{sd}"] = rot(X, -g(f"an{sd}")); S[f"toe2_1_{sd}"] = rot(X, -g(f"to{sd}"))
        G, L, W, T = {}, {}, {}, {}
        I = Quaternion()
        for b, par in s.bones:
            if par is None:
                G[b] = S["root"]; W[b] = S["root"]; L[b] = S["root"]; T[b] = Vector((0, 0, 0)); continue
            G[b] = G[par] @ S.get(b, I)
            if b.startswith("finger"):
                sd = b[-1]; k = {"1_1": 12, "1_2": 14, "2_1": 24, "2_2": 34}[b[6:9]] * (1 + g("fist")) * (1 - g("splay"))
                ax = (s.J[f"finger2_1_{sd}"] - s.J[f"wrist_{sd}"]).cross(s.J[f"finger1_1_{sd}"] - s.J[f"wrist_{sd}"]).normalized()
                fl = (s.J[f"finger2_1_{sd}"] - s.J[f"wrist_{sd}"]).cross(ax).normalized()
                L[b] = Quaternion(fl, math.radians(k) * (1 if sd == "L" else -1) * (1 if b[6] == "2" else .5)); W[b] = W[par] @ L[b]
            else:
                W[b] = G[b] @ s.A.get(b, I); L[b] = W[par].inverted() @ W[b]
            T[b] = T[par] + W[par] @ (s.J[b] - s.J[par])
        pts = []
        for sd in "LR":
            f = f"foot_{sd}"; t = f"toe2_1_{sd}"; a = s.J[f]; q = s.J[t]
            heel = Vector((a.x, a.y + .045, 0)) - a; ball = Vector((q.x, q.y, 0)) - a; tip = Vector((q.x, q.y - .055, .004)) - q
            pts += [("heel" + sd, T[f] + W[f] @ heel), ("ball" + sd, T[f] + W[f] @ ball), ("tip" + sd, T[t] + W[t] @ tip)]
            pts += [("knee" + sd, T[f"lowerleg01_{sd}"] - Z * .055), ("hand" + sd, T[f"wrist_{sd}"] - Z * .03), ("elb" + sd, T[f"lowerarm01_{sd}"] - Z * .045), ("shd" + sd, T[f"upperarm01_{sd}"] - Z * .06)]
        pts += [("pel", T["root"] - Z * .115), ("chest", T["spine01"] - Z * .13), ("head", T["head"] + W["head"] @ Vector((0, -.02, .08)) - Z * .105)]
        z = -min(v.z for _, v in pts) + g("air")
        return L, z, dict(pts), T


# ------------------------------------------------ ciclos: fase 0 = apoyo del pie izquierdo
GAIT = {
    "walk": dict(T=1.04, hip=[(0, 26), (.3, 2), (.55, -14), (.63, -8), (.8, 26), (.92, 30)], kn=[(0, 4), (.13, 16), (.4, 5), (.62, 38), (.74, 60), (.9, 14)],
                 an=[(0, 2), (.1, -5), (.4, 10), (.62, -17), (.78, 2)], to=[(0, 5), (.4, 2), (.58, 24), (.68, 0)], lean=-2, arm=20, el=14, duty=.62, yaw=4, sp=6),
    "jog": dict(T=.72, hip=[(0, 32), (.15, 20), (.36, -10), (.46, -8), (.7, 40), (.85, 46)], kn=[(0, 14), (.13, 36), (.34, 16), (.52, 72), (.64, 88), (.86, 34)],
                an=[(0, 6), (.16, 20), (.37, -22), (.55, -10), (.8, 6)], to=[(0, 6), (.2, 0), (.34, 24), (.46, 0)], lean=8, arm=32, el=78, duty=.36, yaw=7, sp=12),
    "run": dict(T=.58, hip=[(0, 34), (.13, 16), (.32, -18), (.42, -14), (.66, 52), (.82, 58), (.92, 46)], kn=[(0, 16), (.11, 36), (.3, 14), (.47, 78), (.6, 108), (.76, 84), (.9, 32)],
                an=[(0, 4), (.13, 20), (.33, -26), (.5, -16), (.75, 6)], to=[(0, 8), (.2, 0), (.31, 26), (.42, 0)], lean=12, arm=42, el=88, duty=.31, yaw=9, sp=17),
    "sprint": dict(T=.49, hip=[(0, 36), (.11, 14), (.29, -22), (.4, -16), (.62, 58), (.79, 72), (.91, 54)], kn=[(0, 18), (.09, 34), (.27, 12), (.45, 86), (.58, 122), (.74, 98), (.89, 34)],
                   an=[(0, 0), (.12, 18), (.3, -30), (.5, -18), (.75, 6)], to=[(0, 8), (.18, 0), (.28, 28), (.4, 0)], lean=16, arm=46, el=80, duty=.27, yaw=11, sp=21),
    "dribble": dict(T=.46, hip=[(0, 34), (.13, 20), (.32, -9), (.43, -6), (.66, 42), (.82, 50), (.92, 42)], kn=[(0, 26), (.12, 44), (.31, 24), (.48, 70), (.6, 88), (.78, 62), (.9, 34)],
                    an=[(0, 6), (.14, 22), (.33, -20), (.5, -10), (.78, 0)], to=[(0, 6), (.2, 0), (.31, 22), (.42, 0)], lean=19, arm=30, el=72, duty=.33, yaw=10, sp=15, sa=24, hd=-6),
}


def gait(name):
    c = GAIT[name]; f = {k: spline(c[k], 1.0) for k in ("hip", "kn", "an", "to")}

    def pose(t):
        ph = t / c["T"]; w = 2 * math.pi * ph; p = {}
        for sd, o in (("L", 0), ("R", .5)):
            q = (ph + o) % 1
            for k in f:
                p[k + sd] = f[k](q)
            p["ab" + sd] = -2.5; p["hr" + sd] = 3
            s = math.cos(2 * math.pi * (q + .05)); p["sh" + sd] = -s * c["arm"] - 6 + (.12 * c["arm"]) ; p["el" + sd] = c["el"] - s * c["arm"] * .25
            p["sa" + sd] = c.get("sa", 5) + 5 * max(s, 0); p["sr" + sd] = 12 if c["el"] > 40 else 0
        s = math.cos(w + .3)
        p.update(yaw=s * c["yaw"], sp_yaw=-s * c["sp"] - s * c["yaw"], hd_yaw=s * c["sp"], roll=math.sin(w) * 3, sp_roll=-math.sin(w) * 4,
                 pitch=c["lean"] * .45, sp_pitch=c["lean"] * .55, hd_pitch=-c["lean"] * .8 + c.get("hd", 0) * -1, fist=.35)
        # fase de vuelo: dos por ciclo
        fl = .5 - c["duty"]
        if fl > 0:
            h = (ph % .5 - c["duty"]) / fl
            if h > 0:
                p["air"] = 4 * h * (1 - h) * .5 * 9.81 * (fl * c["T"] / 2) ** 2 * .9
        return p
    return pose, c["T"], True


def keyed(keys, loop=False):
    """keys: [(t, {ángulos})]; cada parámetro hereda su último valor si no se indica."""
    names = sorted({k for _, d in keys for k in d}); tr = {}
    for n in names:
        cur, kk = keys[0][1].get(n, 0), []
        for t, d in keys:
            cur = d.get(n, cur); kk.append((t, cur))
        tr[n] = spline(kk)
    return (lambda t: {n: f(t) for n, f in tr.items()}), keys[-1][0], loop


READY = dict(hipL=30, knL=42, anL=14, abL=9, hipR=28, knR=40, anR=14, abR=9, pitch=8, sp_pitch=16, hd_pitch=-14, shL=14, shR=14, saL=22, saR=22, elL=55, elR=55)
STAND = dict(hipL=2, knL=5, abL=4, hipR=0, knR=4, abR=4, pitch=0, sp_pitch=2, hd_pitch=0, shL=4, shR=4, saL=4, saR=4, elL=14, elR=14, anL=2, anR=2)
RUNR = dict(hipL=36, knL=20, hipR=-14, knR=60, anR=-15, pitch=8, sp_pitch=8, shL=-35, shR=30, elL=70, elR=80, saL=12, saR=12, abL=0, abR=0)

CLIPS = {
    "idle": keyed([(0, STAND), (1.4, dict(STAND, sp_pitch=4.5, sp_yaw=3, shL=6, hd_yaw=6, roll=1.5)), (2.8, STAND)], True),
    "defend_ready": keyed([(0, READY), (.35, dict(READY, hipL=36, knL=54, roll=4, sp_roll=-4)), (.7, READY), (1.05, dict(READY, hipR=36, knR=54, roll=-4, sp_roll=4)), (1.4, READY)], True),
    "side_shuffle": keyed([(0, READY), (.18, dict(READY, abL=26, hipL=38, knL=38, air=.02)), (.36, dict(READY, abL=16, abR=4)), (.5, dict(READY, abR=-2, abL=6, air=.02)), (.6, READY)], True),
    "receive_left": keyed([(0, dict(READY, sp_pitch=10)), (.18, dict(hipL=48, knL=38, hrL=38, anL=8, knR=26, hipR=16, sp_yaw=-10, saR=48, saL=38, hd_pitch=24)), (.34, dict(hipL=34, knL=46, hrL=42)), (.6, dict(READY, hrL=0))]),
    "touch_outside_left": keyed([(0, RUNR), (.12, dict(hipL=44, knL=48, hrL=-22, anL=-18, saR=46, saL=30, hipR=4, knR=26)), (.24, dict(hipL=52, knL=16, abL=14, hrL=-14, roll=-5)), (.42, dict(RUNR, hrL=0))]),
    # recorte: apoya fuerte la derecha abierta, el cuerpo cae hacia la izquierda y sale en esa dirección
    "cut_left": keyed([(0, RUNR), (.10, dict(hipR=40, knR=34, abR=24, anR=12, hipL=6, knL=74, roll=6, sp_roll=-14, sp_yaw=-14, saR=58, saL=44, shL=-10, pitch=8, sp_pitch=14)), (.20, dict(hipR=22, knR=62, abR=34, anR=20, hipL=34, knL=66, abL=4, roll=16, sp_roll=-8, yaw=14, sp_yaw=6)),
                       (.34, dict(hipR=-6, knR=22, abR=30, anR=-20, hipL=56, knL=60, abL=18, hrL=26, roll=20, sp_roll=0, yaw=26, sp_yaw=16)), (.48, dict(hipL=30, knL=30, hipR=10, knR=84, abR=12, roll=10, yaw=12)), (.62, dict(RUNR, yaw=0, roll=0, sp_yaw=0, sp_roll=0, hrL=0))]),
    "nutmeg_left": keyed([(0, RUNR), (.10, dict(hipL=-8, knL=62, hrL=30, hipR=22, knR=36, abR=6, saR=50, saL=34, hd_pitch=18)), (.20, dict(hipL=30, knL=18, hrL=34, anL=6)), (.32, dict(hipL=48, knL=30, hrL=16, hd_pitch=0)), (.48, dict(RUNR, hrL=0))]),
    "shot_right_lift": keyed([(0, RUNR), (.14, dict(hipL=40, knL=38, anL=8, hipR=-30, knR=92, anR=-30, abR=12, yaw=-16, sp_yaw=22, shL=44, saL=66, shR=-36, saR=40, elL=30, elR=44, pitch=8, sp_pitch=14, hd_pitch=-6, roll=9)),
                               (.25, dict(hipL=22, knL=40, anL=14, hipR=20, knR=40, anR=-34, yaw=8, sp_yaw=-6, sp_pitch=22, hd_pitch=-4, roll=10)), (.36, dict(hipL=10, knL=34, hipR=56, knR=22, anR=-24, abR=-8, yaw=20, sp_yaw=-20, shL=-20, shR=36, sp_pitch=26, hd_pitch=-10, pitch=4)),
                               (.60, dict(hipR=44, knR=40, anR=0, hipL=34, knL=66, roll=-34, yaw=16, saR=64, saL=44, sp_pitch=22)), (.82, dict(roll=-76, hipR=26, knR=44, hipL=30, knL=58, shR=58, saR=8, elR=52, shL=34, saL=14, elL=56, sp_roll=8, sp_pitch=14, hd_pitch=-8)), (1.2, dict(roll=-82, hipR=10, knR=36, hipL=20, knL=48))]),
    "shot_right": keyed([(0, RUNR), (.16, dict(hipL=26, knL=30, hipR=-36, knR=100, anR=-32, abR=12, yaw=-16, sp_yaw=22, shL=40, saL=60, saR=34)), (.27, dict(hipR=24, knR=30, yaw=8, sp_yaw=-4, hipL=8, knL=20, hd_pitch=20)), (.40, dict(hipR=80, knR=12, yaw=22, sp_yaw=-20, sp_pitch=18, shR=36, shL=-24)), (.72, dict(RUNR, hipR=30, anR=0, abR=0, yaw=0, sp_yaw=0, hd_pitch=0))]),
    # finta: amaga a la derecha con hombro y cadera y sale por la izquierda
    "body_feint": keyed([(0, RUNR), (.14, dict(hipR=36, knR=52, abR=26, anR=16, hipL=14, knL=56, roll=-12, sp_roll=-16, sp_yaw=-26, hd_yaw=10, saR=62, saL=30, sp_pitch=22)), (.28, dict(hipR=30, knR=60, abR=32, roll=-14, sp_roll=-20, sp_yaw=-30)),
                         (.42, dict(hipR=2, knR=26, abR=30, anR=-16, hipL=52, knL=54, abL=20, hrL=20, roll=14, sp_roll=8, sp_yaw=20, saL=58, saR=36)), (.58, dict(hipL=22, knL=30, hipR=18, knR=84, abR=8, roll=8, sp_roll=0)), (.74, dict(RUNR, roll=0, sp_yaw=0, hd_yaw=0, hrL=0))]),
    # croqueta: interior derecho hacia dentro, el izquierdo lo recoge y empuja adelante
    "croqueta": keyed([(0, RUNR), (.13, dict(hipR=30, knR=36, hrR=46, abR=10, anR=8, hipL=10, knL=34, abL=10, saL=56, saR=50, sp_roll=6, sp_pitch=20, hd_pitch=14)), (.24, dict(hipR=26, knR=30, abR=-12, hrR=40, roll=8, abL=20, hipL=16, knL=44)),
                       (.38, dict(hipR=8, knR=30, abR=6, hrR=6, hipL=40, knL=36, hrL=36, abL=8, roll=2, sp_roll=-4)), (.52, dict(hipL=48, knL=20, hrL=10, hipR=-8, knR=44, anR=-18, hd_pitch=0)), (.66, dict(RUNR, hrL=0, hrR=0, roll=0, sp_roll=0))]),
    # salto por encima de la entrada
    "hop_over": keyed([(0, RUNR), (.12, dict(hipR=16, knR=48, anR=18, hipL=60, knL=80, sp_pitch=22, saL=60, saR=64, elL=36, elR=40)), (.26, dict(hipL=78, knL=66, hipR=8, knR=70, anR=-24, abR=12, air=.24, saL=78, saR=74, sp_pitch=16)),
                       (.40, dict(hipL=50, knL=26, hipR=46, knR=96, air=.16)), (.52, dict(hipL=30, knL=36, anL=14, hipR=30, knR=90, air=0, sp_pitch=24)), (.68, dict(RUNR))]),
    # se va del portero por fuera: toque largo con el exterior y cuerpo muy inclinado
    "round_keeper": keyed([(0, RUNR), (.12, dict(hipL=34, knL=60, hrL=-16, abL=4, hipR=14, knR=40, roll=8, sp_roll=10, sp_yaw=14, saL=36, shL=-6, saR=50)), (.24, dict(hipL=50, knL=24, hrL=-26, abL=-10, anL=-14, hipR=0, knR=26, roll=-12, sp_roll=-8, sp_yaw=-16)),
                           (.40, dict(hipL=28, knL=36, abL=0, hipR=44, knR=84, roll=-22, sp_roll=-4, saL=34, shL=-14, elL=50, saR=44, sp_pitch=26)), (.56, dict(hipL=-14, knL=30, anL=-24, hipR=62, knR=62, roll=-20)), (.76, dict(RUNR, roll=0, sp_roll=0, sp_yaw=0, hrL=0))]),
    # defensa: zancada larga al balón que llega tarde
    "lunge_miss": keyed([(0, READY), (.16, dict(hipR=56, knR=62, hipL=8, knL=46, sp_pitch=24, saL=46, saR=40)), (.30, dict(hipR=74, knR=20, anR=6, abR=10, hrR=24, hipL=-22, knL=58, anL=-24, abL=8, pitch=12, sp_pitch=30, shL=44, shR=-30, saL=56, saR=52, hd_pitch=-10)),
                         (.46, dict(hipR=78, knR=42, hipL=-24, knL=64, sp_pitch=36, hd_yaw=24)), (.66, dict(hipR=52, knR=66, hipL=20, knL=70, sp_pitch=30, sp_yaw=20, hd_yaw=44, hrR=0)), (.92, dict(READY, sp_yaw=0, hd_yaw=0))]),
    # caño: entra perfilado (pierna izquierda por delante, cadera abierta), el balón pasa entre las dos y la cadera pivota tarde
    "beaten_side_on": keyed([(0, dict(READY, yaw=-22, hipL=40, knL=46, abL=10, hipR=12, knR=44, abR=14)), (.18, dict(yaw=-46, sp_yaw=18, hipL=52, knL=34, abL=20, hrL=14, hipR=-8, knR=38, abR=24, hrR=18, anR=-10, pitch=6, sp_pitch=14, hd_yaw=22, hd_pitch=2, shL=46, saL=48, elL=34, shR=-20, saR=54, elR=46, roll=-3)),
                             (.36, dict(yaw=-52, sp_yaw=10, hipL=60, knL=26, anL=10, abL=24, hipR=-16, knR=46, abR=28, sp_pitch=20, hd_pitch=12, hd_yaw=26, shL=58, saL=56)), (.54, dict(yaw=-20, sp_yaw=-34, hd_yaw=-40, hd_pitch=4, hipL=40, knL=56, abL=12, hipR=14, knR=62, abR=14, hrR=0, hrL=0, roll=8, shL=70, saL=36, shR=10, saR=60)),
                             (.76, dict(yaw=12, sp_yaw=-24, hd_yaw=-22, hipL=6, knL=40, abL=6, hipR=48, knR=70, abR=6, roll=6, sp_pitch=22, shL=30, shR=-24)), (.98, dict(RUNR, yaw=0, sp_yaw=0, hd_yaw=0, hd_pitch=0, roll=0, hrL=0, hrR=0))]),
    "arms_thrown": keyed([(0, STAND), (.28, dict(shL=62, shR=66, saL=46, saR=50, elL=66, elR=62, sp_pitch=-4, hd_pitch=-14)), (.55, dict(shL=14, shR=12, saL=26, saR=30, elL=8, elR=8, sp_pitch=16, hd_pitch=22)), (1.2, dict(shL=16, shR=16, saL=24, saR=26, elL=22, elR=22)), (2.4, dict(shL=8, shR=8, saL=10, saR=10))]),
    # caño: se abre de piernas, mira abajo y se gira
    "legs_open_beaten": keyed([(0, READY), (.18, dict(abL=30, abR=30, hipL=30, knL=36, hipR=30, knR=36, saL=50, saR=50, sp_pitch=18)), (.36, dict(abL=33, abR=33, hipL=22, knL=26, hipR=22, knR=26, hd_pitch=34, sp_pitch=30)), (.56, dict(abL=22, abR=26, hipL=20, knL=40, hipR=34, knR=54, sp_yaw=-34, hd_yaw=-46, hd_pitch=10, roll=-6)),
                               (.80, dict(RUNR, abL=4, abR=4, sp_yaw=-10, hd_yaw=-14, roll=0)), (.95, dict(RUNR, sp_yaw=0, hd_yaw=0))]),
    # pierde pie y se rehace
    "off_balance": keyed([(0, RUNR), (.16, dict(sp_pitch=36, pitch=20, hipL=64, knL=66, hipR=-6, knR=40, saL=64, saR=70, elL=24, elR=24, roll=-12)), (.34, dict(hipL=30, knL=80, hipR=62, knR=52, pitch=26, sp_pitch=40, roll=10, shR=60)), (.54, dict(hipL=56, knL=50, hipR=4, knR=64, pitch=16, sp_pitch=26, roll=-4)), (.78, dict(RUNR, roll=0))]),
    "get_up": keyed([(0, dict(READY, roll=-84, hipR=30, knR=48, hipL=48, knL=84, shR=46, saR=2, elR=78, shL=40, saL=6, elL=70, sp_roll=6, sp_pitch=22, pitch=-6, yaw=14)), (.30, dict(roll=-48, pitch=14, hipR=74, knR=106, hipL=62, knL=96, shR=30, saR=34, elR=20)), (.56, dict(roll=-10, pitch=34, sp_pitch=30, hipL=84, knL=88, hipR=22, knR=84, anR=-10, elL=40)),
                     (.80, dict(roll=0, pitch=14, sp_pitch=20, hipL=50, knL=56, hipR=6, knR=30, anR=0, yaw=0)), (1.0, dict(RUNR, sp_roll=0))]),
    "slide_tackle": keyed([(0, RUNR), (.18, dict(pitch=-26, hipR=52, knR=22, hipL=30, knL=112, hrL=40, abL=16, sp_pitch=24, shL=-46, saL=40, elL=24, shR=20, saR=48)), (.38, dict(pitch=-58, roll=10, hipR=33, knR=5, anR=8, hipL=34, knL=126, abL=34, hrL=78, sp_pitch=38, hd_pitch=16)),
                            (.75, dict(pitch=-64, hipR=27, knR=8)), (1.3, dict(pitch=-52, hipR=42, knR=34, sp_pitch=40)), (1.9, dict(pitch=-36, hipR=70, knR=80, hipL=52, sp_pitch=36))]),
    "stumble": keyed([(0, RUNR), (.18, dict(pitch=30, sp_pitch=32, hipL=70, knL=62, hipR=0, knR=50, shL=48, shR=58, saL=50, saR=50, elL=30, elR=30)), (.42, dict(pitch=62, sp_pitch=30, hipR=66, knR=96, hipL=20, knL=80, hd_pitch=-44)), (.72, dict(pitch=80, sp_pitch=6, hipR=14, knR=52, hipL=6, knL=36, shL=128, shR=122, elL=62, elR=66)), (1.4, dict(hipR=4, knR=20, hipL=2, knL=14))]),
    # estirada asimétrica: cae sobre el costado izquierdo, mano izquierda rasa al balón, derecha arriba, tronco torsionado y piernas en tijera
    "gk_rush_dive": keyed([(0, RUNR), (.2, dict(READY, hipL=66, knL=92, hipR=40, knR=58, abR=16, sp_pitch=28, sp_yaw=14, saL=40, saR=66, shL=30, shR=40, elL=30, elR=24, splay=.9)), (.42, dict(roll=44, pitch=24, sp_yaw=-20, sp_roll=16, hipL=58, knL=84, hipR=2, knR=26, abR=22, shL=66, saL=26, elL=10, shR=138, saR=30, elR=14, hd_yaw=16, hd_pitch=-14)),
                            (.62, dict(roll=74, pitch=26, sp_yaw=-32, sp_roll=20, sp_pitch=6, hipL=64, knL=96, hipR=-12, knR=18, abR=26, shL=84, saL=12, elL=4, shR=164, saR=26, elR=10, hd_yaw=22, hd_pitch=-22, hd_roll=-14)), (1.1, dict(roll=70, pitch=44, sp_yaw=-20, sp_roll=6, hipL=58, knL=80, hipR=10, knR=44, abR=10, shR=130, saR=20, elR=40, elL=22)), (2.0, dict(roll=34, pitch=70, sp_yaw=-6, hipL=40, knL=66, hipR=20, knR=50, shL=100, shR=108, hd_pitch=-36, hd_roll=0))]),
    "goal_line_slide": keyed([(0, RUNR), (.2, dict(pitch=-32, hipL=58, knL=18, hipR=30, knR=112, hrR=40, abR=16, sp_pitch=28, saL=50, saR=52)), (.45, dict(pitch=-62, roll=-12, hipL=30, knL=3, hipR=32, knR=126, abR=34, hrR=78, sp_pitch=32, shR=-50)), (1.1, dict(pitch=-70, hipL=22, knL=8)), (1.8, dict(pitch=-60, hipL=40, knL=40, sp_pitch=38))]),
    "celebrate_run": None,
    "celebrate_arms": keyed([(0, STAND), (.3, dict(shL=150, shR=150, saL=24, saR=24, elL=12, elR=12, sp_pitch=-8, hd_pitch=-14, splay=.6)), (.8, dict(shL=162, shR=158, air=.12, hipL=14, knL=30, hipR=10, knR=26)), (1.1, dict(air=0, hipL=22, knL=38, hipR=20, knR=36)), (1.6, dict(shL=150, shR=152, hipL=4, knL=8, hipR=2, knR=6))]),
    "hands_on_head": keyed([(0, STAND), (.5, dict(shL=118, shR=118, saL=34, saR=34, elL=128, elR=128, srL=30, srR=30, sp_pitch=-4, hd_pitch=-8)), (1.6, dict(sp_pitch=6, hd_pitch=10)), (2.6, dict(sp_pitch=-2, hd_pitch=-6))]),
    "referee_whistle": keyed([(0, STAND), (.3, dict(shR=74, elR=112, srR=36, saR=16, hd_pitch=-3)), (.9, dict(shL=88, saL=14, elL=4)), (1.8, dict(shL=92, elL=4))]),
    "point_forward": keyed([(0, STAND), (.35, dict(shR=86, saR=6, elR=6, sp_yaw=8)), (1.2, dict(shR=90))]),
    "wave_flag": keyed([(0, STAND), (.3, dict(shR=168, elR=4, saR=4)), (.7, dict(saR=16)), (1.1, dict(saR=2)), (1.5, dict(saR=12))]),
}


def _rise(src, t0, mid):
    """Se levanta desde la postura exacta en la que dejó el clip `src` en el instante t0: sin salto entre los dos."""
    p0 = CLIPS[src][0](t0); return keyed([(0, p0)] + mid + [(1.05, dict(pitch=10, roll=0, sp_pitch=20, sp_yaw=0, sp_roll=0, hipL=34, knL=44, abL=5, hrL=0, hipR=26, knR=38, abR=5, hrR=0, anL=12, anR=12, shL=14, shR=10, saL=14, saR=14, elL=30, elR=30, hd_pitch=12, hd_yaw=0, hd_roll=0)), (1.4, dict(STAND, sp_pitch=8, hd_pitch=14))])


_KNEEL = dict(roll=0, pitch=16, sp_pitch=24, sp_yaw=0, sp_roll=0, hipR=92, knR=100, abR=8, hrR=0, anR=8, hipL=4, knL=94, abL=4, hrL=0, anL=-24, shR=44, saR=14, elR=30, shL=30, saL=22, elL=16, hd_pitch=6)
CLIPS["rise_slide"] = _rise("slide_tackle", 1.68, [(.34, dict(pitch=-14, sp_pitch=40, hipR=88, knR=104, hipL=60, knL=118, shL=-40, saL=30, elL=10)), (.68, _KNEEL)])
CLIPS["rise_line"] = _rise("goal_line_slide", 1.28, [(.34, dict(pitch=-16, roll=0, sp_pitch=42, hipR=88, knR=106, hipL=70, knL=100, abR=14, hrR=20, shR=-40, saR=30, elR=10)), (.68, _KNEEL)])
CLIPS["rise_keeper"] = _rise("gk_rush_dive", 1.77, [(.36, dict(roll=6, pitch=62, sp_pitch=10, hipL=72, knL=98, hipR=58, knR=104, abR=6, shL=62, shR=62, saL=14, saR=14, elL=8, elR=8, hd_pitch=-30)), (.70, _KNEEL)])
for _g in GAIT:
    CLIPS[_g] = gait(_g)


def _celebrate():
    base, T, _ = gait("run")

    def pose(t):
        p = base(t); p.update(shL=70, shR=70, saL=62, saR=62, elL=12, elR=12, sp_pitch=0, hd_pitch=-10, splay=.6, srL=0, srR=0); return p
    return pose, T, True


CLIPS["celebrate_run"] = _celebrate()


def _chase(side):
    """Persecución hombro con hombro: el brazo del lado del rival se extiende para frenarlo."""
    base, T, _ = gait("sprint"); o = "R" if side == "L" else "L"

    def pose(t):
        p = base(t); w = math.sin(2 * math.pi * t / T)
        p.update({f"sh{side}": 58 + 8 * w, f"sa{side}": 26, f"el{side}": 26, f"sr{side}": 0, "splay": .3, "sp_yaw": p["sp_yaw"] * .5 + (-12 if side == "L" else 12)}); return p
    return pose, T, True


CLIPS["chase_reach_left"] = _chase("L"); CLIPS["chase_reach_right"] = _chase("R")


def main():
    prof = json.loads((bc.CHAR / REF / "profile.json").read_text())["generated"]
    rig = Rig({k: v for k, v in prof["rest_joints_m"].items()})
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    J = {b: rig.J[mh.clean(b)] for b, _ in mh.skeleton()[0]}
    arm = bc.build_armature(J, []); arm.animation_data_create()
    pb = arm.pose.bones; info = {}
    for b in pb:
        b.rotation_mode = "QUATERNION"
    for name, (pose, T, loop) in CLIPS.items():
        n = round(T * FPS); act = bpy.data.actions.new(name); act.use_fake_user = True; arm.animation_data.action = act
        prev, contacts = {}, {"L": [], "R": []}
        for i in range(n + 1):
            L, z, pts, _ = rig.solve(pose(i * T / n))
            for b, q in L.items():
                if b in prev and prev[b].dot(q) < 0:
                    q = -q
                prev[b] = q.copy(); pb[b].rotation_quaternion = q
                pb[b].keyframe_insert("rotation_quaternion", frame=i)
            pb["root"].location = (0, 0, z - rig.J["root"].z); pb["root"].keyframe_insert("location", frame=i)
            for sd in "LR":
                contacts[sd].append((pts["ball" + sd].z + z, pts["ball" + sd].y))
        c = dict(duration=round(T, 4), loop=loop)
        if name in GAIT or name in ("celebrate_run", "chase_reach_left", "chase_reach_right"):      # velocidad real: lo que retrocede el pie apoyado
            v = [(b[1] - a[1]) * n / T for s_ in contacts.values() for a, b in zip(s_, s_[1:]) if a[0] < .022 and b[0] < .022]
            c["speed_mps"] = round(float(np.median(v)), 3); c["foot_strike_phase"] = {"left": 0, "right": .5}
        info[name] = c
    arm.animation_data.action = None
    out = mh.LIB / "animations"; out.mkdir(exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(out / "football_core.glb"), export_format="GLB", export_yup=True, export_animations=True,
                              export_animation_mode="ACTIONS", export_force_sampling=False, export_optimize_animation_size=True, export_skins=True)
    contact = {"receive_left": .18, "touch_outside_left": .18, "cut_left": .30, "nutmeg_left": .20, "body_feint": .42, "croqueta": .20, "hop_over": .28, "round_keeper": .24, "lunge_miss": .32, "legs_open_beaten": .34, "beaten_side_on": .36, "off_balance": .20, "get_up": 0, "shot_right_lift": .25, "shot_right": .27, "slide_tackle": .38, "gk_rush_dive": .55, "goal_line_slide": .45}
    for k, v in contact.items():
        info[k]["contact_time"] = v
    (out / "clips.json").write_text(json.dumps(dict(fps=FPS, reference_rig=REF, reference_root_height_m=round(rig.J["root"].z, 4), clips=info), indent=2) + "\n")
    print(json.dumps({k: v.get("speed_mps") for k, v in info.items() if "speed_mps" in v}))


if __name__ == "__main__":
    main()
