"""Lector numpy de los datos CC0 de MakeHuman (source_data/). Sin dependencias de Blender.

Sistema original: Y arriba, +Z frente, decímetros. to_blender() pasa a metros, Z arriba, frente = -Y.
"""
import gzip, json, struct
from functools import lru_cache
from pathlib import Path
import numpy as np

LIB = Path(__file__).resolve().parents[1]
SRC = LIB / "source_data"
_DT = {"Uint32Array": "<u4", "Uint16Array": "<u2", "Uint8Array": "u1", "Float32Array": "<f4"}

# Huesos que se conservan; el resto se funde en su antecesor más cercano de esta lista.
KEEP = ["root", "spine04", "spine02", "spine01", "neck01", "head", "jaw"]
for _s in ("L", "R"):
    KEEP += [f"{b}.{_s}" for b in (
        "eye", "clavicle", "upperarm01", "lowerarm01", "lowerarm02", "wrist",
        "finger1-1", "finger1-2", "finger2-1", "finger2-2", "upperleg01", "lowerleg01", "foot", "toe2-1")]
FINGERS = {f"finger{i}-{j}": f"finger2-{min(j, 2)}" for i in (2, 3, 4, 5) for j in (1, 2, 3)}
TOES = {f"toe{i}-{j}": "toe2-1" for i in range(1, 6) for j in range(1, 4)}
REGION = dict(head=0, neck=1, torso=2, hips=3, upperarm=4, forearm=5, hand=6, thigh=7, shin=8, foot=9)
N_BODY = 13380


def read_pack(path):
    b = gzip.open(path).read()
    n = struct.unpack_from("<I", b, 4)[0]
    h = json.loads(b[8:8 + n])
    return h["meta"], {a["name"]: np.frombuffer(b, _DT[a["type"]], a["length"], 8 + n + a["offset"])
                       for a in h["arrays"]}


@lru_cache(None)
def base():
    return read_pack(SRC / "base.pack")


@lru_cache(None)
def _targets():
    return read_pack(SRC / "targets.pack")


@lru_cache(None)
def target(name):
    meta, a = _targets()
    s, c, sc = meta["targets"][name]
    sl = slice(s, s + c)
    idx = np.cumsum(a["idx"][sl].astype(np.int64))
    out = np.empty((c, 3), np.float32)
    for k, ax in enumerate("xyz"):
        d = (a[ax + "lo"][sl].astype(np.uint16) | (a[ax + "hi"][sl].astype(np.uint16) << 8)).astype(np.int16)
        out[:, k] = np.cumsum(d.astype(np.int64)) * sc
    return idx, out


def target_names():
    return list(_targets()[0]["targets"])


def add(P, name, w):
    if w:
        i, v = target(name)
        P[i] += v * w


def macro(P, muscle=0.6, weight=0.5, african=0.0, asian=0.0, old=0.0):
    """Mezcla macro de MakeHuman para varón joven/mayor (muscle, weight en 0..1)."""
    for eth, w in (("caucasian", 1 - african - asian), ("african", african), ("asian", asian)):
        add(P, f"macrodetails/{eth}-male-young", w * (1 - old))
        add(P, f"macrodetails/{eth}-male-old", w * old)

    def tri(v):
        return {"min": max(0, 1 - 2 * v), "average": 1 - abs(2 * v - 1), "max": max(0, 2 * v - 1)}
    for m, wm in tri(muscle).items():
        for g, wg in tri(weight).items():
            for age, wa in (("young", 1 - old), ("old", old)):
                add(P, f"macrodetails/universal-male-{age}-{m}muscle-{g}weight", wm * wg * wa)


def slider(P, name, v):
    """'nose/nose-hump': +0.4 → -incr/up/out/forward, negativo → opuesto. 'x-' se aplica a l- y r-."""
    T = _targets()[0]["targets"]
    grp, base_ = name.split("/", 1)
    names = [f"{grp}/{base_}"]
    if not any(k.startswith(names[0]) for k in T):
        names = [f"{grp}/l-{base_}", f"{grp}/r-{base_}"]
    pos = ("-incr", "-up", "-out", "-forward", "-convex", "-uncompress", "")
    neg = ("-decr", "-down", "-in", "-backward", "-concave", "-compress")
    for n in names:
        for suf in (pos if v >= 0 else neg):
            if n + suf in T:
                add(P, n + suf, abs(v))
                break
        else:
            raise KeyError(name)


def fit_proxy(meta, a, P):
    r = a["refs"].reshape(-1, 3)
    w = a["weights"].reshape(-1, 3)
    s = [abs(P[i][k] - P[j][k]) / d for k, (i, j, d) in enumerate(meta["scale"])]
    return (P[r] * w[..., None]).sum(1) + a["offsets"].reshape(-1, 3) * np.array(s, np.float32)


def faces_of(a, tri_as_quad=True):
    """Lista de caras (tuplas) y de índices UV."""
    if "faceSizes" in a:
        q = a["faceVerts"].reshape(-1, 4); u = a["faceUVs"].reshape(-1, 4)
        sizes = a["faceSizes"]
        return [tuple(f[:n]) for f, n in zip(q.tolist(), sizes)], [tuple(f[:n]) for f, n in zip(u.tolist(), sizes)]
    q = a["faceVerts"].reshape(-1, 4).tolist(); u = a["faceUVs"].reshape(-1, 4).tolist()
    return [tuple(f) for f in q], [tuple(f) for f in u]


def clean(name):
    return name.replace(".", "_").replace("-", "_")


@lru_cache(None)
def skeleton():
    """[(nombre, padre)], y matriz densa de pesos (n_verts, n_bones) ya reducida."""
    meta, a = base()
    parent = {b["name"]: b["parent"] for b in meta["bones"]}

    def resolve(b):
        while b:
            stem, _, side = b.partition(".")
            alt = FINGERS.get(stem) or TOES.get(stem)
            if alt:
                return f"{alt}.{side}"
            if b in KEEP:
                return b
            b = parent[b]
        return "root"
    order = KEEP
    col = {b: i for i, b in enumerate(order)}
    remap = np.array([col[resolve(b["name"])] for b in meta["bones"]])
    W = np.zeros((meta["vertexCount"], len(order)), np.float32)
    off = a["wOff"]
    vi = np.repeat(np.arange(meta["vertexCount"]), np.diff(off))
    np.add.at(W, (vi, remap[a["wBone"]]), a["wVal"])
    W /= np.maximum(W.sum(1, keepdims=True), 1e-6)
    bones = [(b, resolve(parent[b]) if parent[b] else None) for b in order]
    return bones, W


def joints(P):
    meta, _ = base()
    J = meta["joints"]
    return {b: P[J[b + "____head"]].mean(0) for b in KEEP}


def to_blender(P, scale, floor):
    Q = np.empty_like(P)
    Q[:, 0], Q[:, 1], Q[:, 2] = P[:, 0], -P[:, 2], P[:, 1] - floor
    return Q * scale
