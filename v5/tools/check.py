"""Comprova la prova exportada tal com la llegeix el vídeo (60 fps): lliscament del peu de suport, contacte bota-pilota amb la malla real, salts i creuaments."""
import json, struct
import numpy as np
from perform import *
J = json.loads((OUT / "performance.json").read_text()); D = np.frombuffer((OUT / "performance.bin").read_bytes(), "<f4"); n = J["frames"]; NBN = len(J["bones"]); ST = NBN * 4 + 3; ball = np.array(J["ball"])
def glb(model):
    p = ROOT / "asset-library" / "characters" / model / f"{model.split('/')[-1]}.glb"; b = p.read_bytes(); k = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + k]); return j, b[20 + k + 8:]
def acc(j, bin_, i):
    a = j["accessors"][i]; v = j["bufferViews"][a["bufferView"]]; ty = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]]; c = {"SCALAR": 1, "VEC3": 3, "VEC4": 4, "VEC2": 2, "MAT4": 16}[a["type"]]; o = v.get("byteOffset", 0) + a.get("byteOffset", 0); s = v.get("byteStride"); sz = np.dtype(ty).itemsize * c
    return np.frombuffer(bin_, ty, a["count"] * c, o).reshape(-1, c) if not s or s == sz else np.stack([np.frombuffer(bin_, ty, c, o + s * q) for q in range(a["count"])])
def mats(q, t): x, y, z, w = q; return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), t[0]], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), t[1]], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), t[2]], [0, 0, 0, 1.]])
def mesh_at(id, meshes, fr):
    """Posició al món dels vèrtexs de les malles indicades al fotograma de 120 Hz `fr`."""
    a = J["actors"][id]; j, bn = glb(a["model"]); N = j["nodes"]; par = {c: i for i, q in enumerate(N) for c in q.get("children", [])}; name = {q.get("name"): i for i, q in enumerate(N)}; M = D[a["offset"] + fr * ST:][:ST]; loc = {}
    for i, q in enumerate(N): loc[i] = mats(q.get("rotation", [0, 0, 0, 1]), q.get("translation", [0, 0, 0]))
    for k, b in enumerate(J["bones"]): i = name[b]; loc[i] = mats(M[k * 4:k * 4 + 4], M[-3:] if b == "root" else N[i].get("translation", [0, 0, 0]))
    for b, k in (("upperleg01_L", "leg"), ("upperleg01_R", "leg"), ("upperarm01_L", "arm"), ("upperarm01_R", "arm"), ("head", "head")):
        if a.get("body"): loc[name[b]] = loc[name[b]] @ np.diag([*np.broadcast_to(a["body"][k], 3), 1.])
    W = {}
    def w(i):
        if i not in W: W[i] = (w(par[i]) if i in par else np.eye(4)) @ loc[i]
        return W[i]
    x, z, y = a["track"][fr]; G = np.array([[np.cos(y), 0, np.sin(y), x], [0, 1, 0, 0], [-np.sin(y), 0, np.cos(y), z], [0, 0, 0, 1]]); V = []
    for i, q in enumerate(N):
        if "mesh" in q and j["meshes"][q["mesh"]]["name"] in meshes:
            sk = j["skins"][q["skin"]]; ib = acc(j, bn, sk["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1); B_ = np.stack([w(k) @ ib[m] for m, k in enumerate(sk["joints"])])
            for p in j["meshes"][q["mesh"]]["primitives"]: at = p["attributes"]; v = acc(j, bn, at["POSITION"]); ji = acc(j, bn, at["JOINTS_0"]); wt = acc(j, bn, at["WEIGHTS_0"]).astype(float); wt = wt / wt.sum(1, keepdims=True); m = (B_[ji] * wt[..., None, None]).sum(1); V.append((m @ np.c_[v, np.ones(len(v))][..., None])[:, :3, 0])
    return (G @ np.c_[np.vstack(V), np.ones(sum(map(len, V)))].T).T[:, :3]
def gap(i): return float(np.linalg.norm(mesh_at("messi", {"boots"}, i) - ball[i], axis=1).min() - .11)
if __name__ == "__main__" and sys.argv[1:] == ["gaps"]: print(json.dumps([[gap(round(c["t"] * HZ) + k) for k in range(-5, 1)] for c in J["touches"]]))
elif __name__ == "__main__":
    for c in J["touches"]:
        i = round(c["t"] * HZ); print("toc", c["t"], c["foot"], [(k, round(gap(i + k) * 100, 1)) for k in (-8, -5, -3, -1, 0, 2, 4)], "cm entre bota i pilota")
    for id in ("messi", "paredes", "nacho"):
        lo = [mesh_at(id, {"boots"}, f)[:, 1].min() * 100 for f in range(0, n, 12)]; print(id, "sola de la bota respecte de la gespa (cm):", round(min(lo), 1), "a", round(max(lo), 1), [round(float(x), 1) for x in lo][:26])
    g = [np.linalg.norm(mesh_at("messi", {"boots", "socks", "limbs"}, f) - ball[f], axis=1).min() * 100 - 11 for f in range(0, n, 2)]; print("pilota dins del cos (cm):", [(round(2 * k / HZ, 2), round(float(x), 1)) for k, x in enumerate(g) if x < -.8])
    for id in ("messi", "paredes", "nacho"):          # mesura independent del detector: el punt de la sola que toca a terra, s'ha mogut fins al fotograma següent?
        sl = []; V = [mesh_at(id, {"boots"}, f) for f in range(0, n, 2)]; half = V[0]
        for k in range(len(V) - 1):
            low = np.flatnonzero((V[k][:, 1] < .008) & (V[k + 1][:, 1] < .008))
            if len(low) > 2: sl.append((float(np.median(np.hypot(*(V[k + 1][low] - V[k][low])[:, [0, 2]].T))) * 60, round(k / 60, 2)))
        x = np.array([q[0] for q in sl]); print(id, f"sola en contacte: {len(sl)} fotogrames, llisca mediana {np.median(x):.2f} m/s, p90 {np.percentile(x, 90):.2f}, pitjors", [(round(a, 1), t) for a, t in sorted(sl, reverse=True)[:8]])
