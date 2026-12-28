"""Motion matching: capturas de CMU + trayectorias planificadas → animations/messi_getafe_motion.(bin|json)

1. database(): cada captura, su espejo y varias velocidades de reproducción → poses locales + rasgos.
2. match(): cada 0,1 s busca el fotograma cuya pose y trayectoria futura encajan mejor y funde sin saltos (inercialización).
3. plant(): los pies apoyados quedan clavados al césped (IK de dos huesos).
4. touches(): los toques de Messi se colocan donde la zancada adelanta de verdad la bota.
Uso: motion_match.py [carpeta data/ de cmu-mocap]. La base procesada se guarda en mocap/cmu_db.npz: después no hace falta la descarga.
"""
import glob, json, os, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
LIB = Path(__file__).resolve().parents[1]; DB = LIB / "mocap" / "cmu_db.npz"; FPS = 60
MAP = dict(root="Hips", spine04="LowerBack", spine02="Spine", spine01="Spine1", neck01="Neck", head="Head")
for a, b in (("L", "Left"), ("R", "Right")):
    MAP.update({f"clavicle_{a}": b + "Shoulder", f"upperarm01_{a}": b + "Arm", f"lowerarm01_{a}": b + "ForeArm", f"wrist_{a}": b + "Hand", f"upperleg01_{a}": b + "UpLeg", f"lowerleg01_{a}": b + "Leg", f"foot_{a}": b + "Foot", f"toe2_1_{a}": b + "ToeBase"})
PARENT = dict(root=None, spine04="root", spine02="spine04", spine01="spine02", neck01="spine01", head="neck01")
for a in "LR": PARENT.update({f"clavicle_{a}": "spine01", f"upperarm01_{a}": f"clavicle_{a}", f"lowerarm01_{a}": f"upperarm01_{a}", f"wrist_{a}": f"lowerarm01_{a}", f"upperleg01_{a}": "root", f"lowerleg01_{a}": f"upperleg01_{a}", f"foot_{a}": f"lowerleg01_{a}", f"toe2_1_{a}": f"foot_{a}"})
B = list(PARENT); I = {b: i for i, b in enumerate(B)}; PAR = [-1 if PARENT[b] is None else I[PARENT[b]] for b in B]
SWAP = [I[b[:-1] + {"L": "R", "R": "L"}[b[-1]]] if b[-2:] in ("_L", "_R") else I[b] for b in B]
SKIP = {f"127_{i}" for i in (23, 24, 29, 30, 31, 32, 37, 38)} | {"128_04", "06_06", "06_08", "06_09"}      # agacharse, tirarse o botar un balón
RATES = (.88, 1.0, 1.14, 1.3, 1.46, 1.62)


# ---------- cuaterniones (x, y, z, w)
def qm(a, b):
    ax, ay, az, aw = np.moveaxis(a, -1, 0); bx, by, bz, bw = np.moveaxis(b, -1, 0)
    return np.stack([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz], -1)
qc = lambda q: q * np.array([-1, -1, -1, 1.]); qn = lambda q: q / np.linalg.norm(q, axis=-1, keepdims=True)
def qr(q, v): u = q[..., :3]; t = 2 * np.cross(u, v); return v + q[..., 3:] * t + np.cross(u, t)
def qy(a): a = np.asarray(a, float); o = np.zeros(a.shape + (4,)); o[..., 1] = np.sin(a / 2); o[..., 3] = np.cos(a / 2); return o
def qax(ax, a): a = np.asarray(a, float)[..., None]; return np.concatenate([np.asarray(ax) * np.sin(a / 2), np.cos(a / 2)], -1)
def arc(a, b):
    a = a / np.linalg.norm(a, axis=-1, keepdims=True); b = b / np.linalg.norm(b, axis=-1, keepdims=True); return qn(np.concatenate([np.cross(a, b), 1 + (a * b).sum(-1, keepdims=True)], -1))
def nl(a, b, u): b = np.where((a * b).sum(-1, keepdims=True) < 0, -b, b); return qn(a + (b - a) * u)
def mat2q(M):
    K = np.zeros(M.shape[:-2] + (4, 4)); m = lambda i, j: M[..., i, j]
    K[..., 0, 0] = m(0, 0) - m(1, 1) - m(2, 2); K[..., 1, 1] = m(1, 1) - m(0, 0) - m(2, 2); K[..., 2, 2] = m(2, 2) - m(0, 0) - m(1, 1); K[..., 3, 3] = m(0, 0) + m(1, 1) + m(2, 2)
    for (a, b, v) in ((0, 1, m(0, 1) + m(1, 0)), (0, 2, m(0, 2) + m(2, 0)), (1, 2, m(1, 2) + m(2, 1)), (0, 3, m(2, 1) - m(1, 2)), (1, 3, m(0, 2) - m(2, 0)), (2, 3, m(1, 0) - m(0, 1))): K[..., a, b] = K[..., b, a] = v
    return np.linalg.eigh(K)[1][..., -1]
def gauss(a, s):
    r = int(3 * s); k = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2); k /= k.sum(); a = np.asarray(a, float); p = np.concatenate([2 * a[:1] - a[r:0:-1] if len(a) > r else np.repeat(a[:1], r, 0), a, 2 * a[-1:] - a[-2:-r - 2:-1] if len(a) > r else np.repeat(a[-1:], r, 0)])
    return np.stack([np.convolve(p[:, j], k, "valid") for j in range(a.shape[1])], 1) if a.ndim > 1 else np.convolve(p, k, "valid")


class Rig:
    def __init__(s, model):
        J = json.loads((LIB / "characters" / model / "profile.json").read_text())["generated"]["rest_joints_m"]; s.J = np.array([J[b] for b in B], float)
        s.off = np.array([s.J[i] - (s.J[p] if p >= 0 else 0) for i, p in enumerate(PAR)]); s.off[0] = 0; s.hip = s.J[0, 1]; s.ankle = s.J[I["foot_L"], 1]; s.toe = s.J[I["toe2_1_L"], 1]
    def fk(s, q, root):
        G = [None] * len(B); P = [None] * len(B)
        for i, p in enumerate(PAR):
            if p < 0: G[i] = q[..., i, :]; P[i] = root
            else: G[i] = qm(G[p], q[..., i, :]); P[i] = P[p] + qr(G[p], np.broadcast_to(s.off[i], P[p].shape))
        return np.stack(G, -2), np.stack(P, -2)


def retarget(names, R, P, rig):
    """Rotaciones mundo relativas a la pose en T de la captura, aplicadas a nuestro esqueleto en pose en T."""
    j = {n: i for i, n in enumerate(names)}; T = P[0]; q = mat2q(R); child = dict(upperarm01="lowerarm01", lowerarm01="wrist", upperleg01="lowerleg01", lowerleg01="foot", foot="toe2_1"); W = np.zeros((len(P) - 1, len(B), 4))
    for b in B:
        k = b[:-2]; a = np.array([0, 0, 0, 1.]); src = b
        if k == "toe2_1": k = "foot"; src0 = f"foot_{b[-1]}"
        else: src0 = b
        if k in child: c = f"{child[k]}_{b[-1]}"; a = arc(rig.J[I[c]] - rig.J[I[src0]], T[j[MAP[c]]] - T[j[MAP[src0]]])
        if k == "wrist" or b.startswith("wrist"): c = f"wrist_{b[-1]}"; o = f"lowerarm01_{b[-1]}"; a = arc(rig.J[I[c]] - rig.J[I[o]], T[j[MAP[c]]] - T[j[MAP[o]]])
        w = qm(q[1:, j[MAP[src]]], np.broadcast_to(qc(q[0, j[MAP[src]]]), (len(P) - 1, 4))); W[:, I[b]] = qm(w, np.broadcast_to(a, w.shape))
    for a in "LR": W[:, I[f"toe2_1_{a}"]] = nl(W[:, I[f"foot_{a}"]], W[:, I[f"toe2_1_{a}"]], .6)
    L = W.copy()
    for i, p in enumerate(PAR):
        if p >= 0: L[:, i] = qm(qc(W[:, p]), W[:, i])
    leg = lambda Q: np.linalg.norm(Q[I["upperleg01_L"]] - Q[I["lowerleg01_L"]]) + np.linalg.norm(Q[I["lowerleg01_L"]] - Q[I["foot_L"]])
    src = np.array([T[j[MAP[b]]] for b in B]); return qn(L), P[1:, 0] * leg(rig.J) / leg(src)


def database(src):
    import bvh
    rig = Rig("messi_2007"); clips = []
    for f in sorted(glob.glob(f"{src}/*/*.bvh")):
        n = os.path.basename(f)[:-4]
        if n[:3] in ("10_", "11_") or n in SKIP: continue
        names, R, P, _ = bvh.load(f, FPS); q, root = retarget(names, R, P, rig)
        if n == "38_04": q, root = q[:900], root[:900]
        clips.append((n, q.astype(np.float32), root.astype(np.float32)))
    np.savez_compressed(DB, names=np.array([c[0] for c in clips]), ln=np.array([len(c[1]) for c in clips]), q=np.round(np.concatenate([c[1] for c in clips]) * 32767).astype(np.int16), root=np.concatenate([c[2] for c in clips])); print("capturas", len(clips), "fotogramas", sum(len(c[1]) for c in clips))


HOR = (8, 16, 26, 38)
def features():
    """Une todas las variantes en una sola tabla. Cada fila: pose local respecto al marco de avance + rasgos."""
    z = np.load(DB); rig = Rig("messi_2007"); out = dict(q=[], h=[], F=[], end=[], con=[], tag=[]); i0 = 0; tot = 0
    for n, ln in zip(z["names"], z["ln"]):
        q0 = qn(z["q"][i0:i0 + ln].astype(float)); r0 = z["root"][i0:i0 + ln].astype(float); i0 += ln
        for mir in (0, 1):
            q, r = q0, r0
            if mir: q = q0[:, SWAP] * np.array([1, -1, -1, 1.]); r = r0 * np.array([-1, 1, 1.])
            for rate in RATES:
                m = int((ln - 1) / rate); x = np.arange(m) * rate; k = x.astype(int); u = (x - k)[:, None]; Q = nl(q[k], q[k + 1], u[..., None]); H = r[k] * (1 - u) + r[k + 1] * u
                if m < 24: continue
                fw = qr(Q[:, 0], np.array([0, 0, 1.])); ya = gauss(np.unwrap(np.arctan2(fw[:, 0], fw[:, 2])), 7); c = gauss(H[:, [0, 2]], 7); vel = np.gradient(c, axis=0) * FPS
                inv = qy(-ya); Q = Q.copy(); Q[:, 0] = qm(inv, Q[:, 0]); d = np.zeros((m, 3)); d[:, 0] = H[:, 0] - c[:, 0]; d[:, 2] = H[:, 2] - c[:, 1]; hl = qr(inv, d); hl[:, 1] = H[:, 1]
                _, P = rig.fk(Q, hl); W = qr(qy(ya)[:, None], P) + np.stack([c[:, 0], 0 * ya, c[:, 1]], 1)[:, None]
                ft = np.stack([W[:, I["toe2_1_L"]], W[:, I["toe2_1_R"]]], 1); fv = np.gradient(ft, axis=0) * FPS; lo = np.percentile(ft[..., 1], 4); con = (np.linalg.norm(fv[..., [0, 2]], axis=-1) < 1.3 * rate) & (ft[..., 1] < lo + .06)
                feats = [np.concatenate([P[:, I["foot_L"]], P[:, I["foot_R"]]], 1) * 1.5, qr(inv[:, None], fv).reshape(m, 6) * .11]
                ext = np.arange(m)[:, None] + np.array(HOR); e = np.minimum(ext, m - 1); over = (ext - e)[..., None] / FPS; ve = vel[max(0, m - 8):].mean(0)
                tp = c[e] + over * ve - c[:, None]; tl = qr(inv[:, None], np.stack([tp[..., 0], 0 * tp[..., 0], tp[..., 1]], -1))[..., [0, 2]]; dy = ya[e] - ya[:, None]
                feats += [(tl * np.array([1.5, 1.25, 1., .7])[None, :, None]).reshape(m, 8) * 1.6, np.sin(dy) * .8, np.cos(dy) * .8]
                out["q"].append(Q); out["h"].append(hl); out["F"].append(np.concatenate(feats, 1)); out["con"].append(con); out["end"].append(np.full(m, tot + m - 1)); out["tag"] += [f"{n}{'m' if mir else ''}x{rate}"] * m; tot += m
    r = {k: np.concatenate(v) if k != "tag" else np.array(v) for k, v in out.items()}; r["F"] = r["F"].astype(np.float32); r["F2"] = (r["F"] ** 2).sum(1); r["ok"] = np.arange(tot) < r["end"] - 8; r["slow"] = np.array([float(t.split("x")[1]) < 1.2 for t in r["tag"]]); print("base", tot, "poses"); return r


def match(D, tr):
    X, Z, ya = (np.array(tr[k], float) for k in ("x", "z", "yaw")); N = len(X); Q = np.zeros((N, len(B), 4)); H = np.zeros((N, 3)); C = np.zeros((N, 2), bool); used = {}
    cur = -1; oq = np.tile([0, 0, 0, 1.], (len(B), 1)); oh = np.zeros(3); age = 99; BL = 15; step = 6; jumps = 0
    for i in range(N):
        if cur < 0 or i % step == 0 or cur >= D["end"][cur] - 1:
            e = np.minimum(i + np.array(HOR), N - 1); d = np.stack([X[e] - X[i], 0 * X[e], Z[e] - Z[i]], 1); tl = qr(qy(np.full(len(HOR), -ya[i])), d)[:, [0, 2]]; dy = ya[e] - ya[i]
            t = np.concatenate([(tl * np.array([1.5, 1.25, 1., .7])[:, None]).ravel() * 1.6, np.sin(dy) * .8, np.cos(dy) * .8]); nx = min(cur + 1, len(D["F"]) - 1) if cur >= 0 else -1; pose = D["F"][nx, :12] if cur >= 0 else np.zeros(12); g = np.concatenate([pose, t]).astype(np.float32); W = D["F"]
            if cur < 0: cost = ((W[:, 12:] - g[12:]) ** 2).sum(1)
            else: cost = D["F2"] - 2 * W @ g + (g @ g)
            cost = np.where(D["ok"], cost + (D["slow"] * .45 if tr["dribble"] else 0), 1e9); j = int(cost.argmin())
            stay = cost[nx] if cur >= 0 and cur < D["end"][cur] - 1 else 1e9
            if cur < 0: cur = j
            elif cost[j] + .22 < stay * .80 and abs(j - nx) > 6:
                pq = qm(Q[i - 1], qc(D["q"][j])); pq = np.where(pq[..., 3:] < 0, -pq, pq); oq = pq; oh = H[i - 1] - D["h"][j]; age = 0; cur = j; jumps += 1
            else: cur = min(cur + 1, D["end"][cur])
        else: cur += 1
        u = min(1, age / BL); k = 1 - u * u * u * (u * (6 * u - 15) + 10); age += 1
        Q[i] = nl(D["q"][cur], qm(oq, D["q"][cur]), k) if k > 0 else D["q"][cur]; H[i] = D["h"][cur] + oh * k; C[i] = D["con"][cur]; tg = D["tag"][cur].split("x")[0]; used[tg] = used.get(tg, 0) + 1
    return Q, H, C, jumps, used


def leg_ik(rig, G, P, sd, tgt, w):
    """Devuelve rotaciones mundo corregidas de muslo y pierna para que el tobillo llegue a tgt; el pie conserva su orientación."""
    h, k, f = I[f"upperleg01_{sd}"], I[f"lowerleg01_{sd}"], I[f"foot_{sd}"]; Hp, Kp, A = P[:, h], P[:, k], P[:, f]; T = A + (tgt - A) * w[:, None]; a = np.linalg.norm(rig.off[k]); b = np.linalg.norm(rig.off[f]); v = T - Hp; d = np.linalg.norm(v, axis=1); dl = np.clip(d, .35, (a + b) * .997); T = Hp + v / d[:, None] * dl[:, None]
    side = qr(G[:, h], np.array([1., 0, 0])); n = np.cross(A - Hp, Kp - Hp); m = (n * side).sum(1, keepdims=True); n = n - side * np.maximum(m, 0) - side * .035      # plano de la rodilla: continuo aunque la pierna esté casi recta
    n = np.stack([gauss(n[:, c], 1.5) for c in range(3)], 1)
    x = v / d[:, None]; n = n - (n * x).sum(1, keepdims=True) * x; n /= np.linalg.norm(n, axis=1, keepdims=True); y = np.cross(n, x); ca = np.clip((a * a + dl * dl - b * b) / (2 * a * dl), -1, 1); sa = np.sqrt(1 - ca * ca); K = Hp + (x * ca[:, None] + y * sa[:, None]) * a
    G[:, h] = qm(arc(Kp - Hp, K - Hp), G[:, h]); G[:, k] = qm(arc(A - Kp, T - K), G[:, k]); return G


def to_local(G):
    L = G.copy()
    for i, p in enumerate(PAR):
        if p >= 0: L[:, i] = qm(qc(G[:, p]), G[:, i])
    return qn(L)


def calm(L, lim=26., sg=.8, passes=6):
    """Quita latigazos: donde una articulación supera la velocidad humana se suaviza solo ese tramo."""
    for i in range(1, len(L)): L[i] = np.where((L[i] * L[i - 1]).sum(-1, keepdims=True) < 0, -L[i], L[i])
    for _ in range(passes):
        v = 2 * np.arccos(np.clip(np.abs((L[1:] * L[:-1]).sum(-1)), 0, 1)) * FPS; bad = np.zeros(L.shape[:2]); bad[1:] = np.maximum(bad[1:], v > lim); bad[:-1] = np.maximum(bad[:-1], v > lim)
        if not bad.any(): break
        for b in np.flatnonzero(bad.any(0)):
            w = np.clip(gauss(np.array([bad[max(0, i - 3):i + 4, b].max() for i in range(len(L))]), 1.5), 0, 1)[:, None]; L[:, b] = qn(L[:, b] * (1 - w) + gauss(L[:, b], 2.2) * w)
    g = np.stack([gauss(L[:, b], sg) for b in range(L.shape[1])], 1); return qn(g)


def runs(m, lo):
    out = []; i = 0
    while i < len(m):
        if m[i]:
            j = i
            while j < len(m) and m[j]: j += 1
            if j - i >= lo: out.append((i, j))
            i = j
        else: i += 1
    return out
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def finish(rig, tr, Q, H, C, plan):
    X, Z, ya, lean = (np.array(tr[k], float) for k in ("x", "z", "yaw", "lean")); N = len(X); base = Rig("messi_2007"); s = rig.hip / base.hip; Yq = qy(ya)
    Q = Q.copy(); Q[:, 0] = qm(qm(Yq, qax([0, 0, 1.], -gauss(lean, 5) * .55)), Q[:, 0]);
    if tr["dribble"]:                                            # conducción: tronco echado sobre el balón y cadera algo más baja
        v = gauss(np.hypot(np.gradient(X), np.gradient(Z)) * FPS, 8); k = smooth(1.5, 5, v)
        for b, g in (("root", .075), ("spine04", .10), ("spine02", .085), ("neck01", -.07), ("head", -.07)): Q[:, I[b]] = qm(Q[:, I[b]], qax([1., 0, 0], k * g))
        H = H - np.stack([0 * k, .055 * k, 0 * k], 1)
    root = qr(Yq, H * s); root[:, 0] += X; root[:, 2] += Z; G, P = rig.fk(Q, root); fr = np.arange(N); tg = {}; slip = []
    # altura: el apoyo más bajo toca el césped
    low = np.minimum.reduce([P[:, I[f"toe2_1_{a}"], 1] - rig.toe for a in "LR"] + [P[:, I[f"foot_{a}"], 1] - rig.ankle for a in "LR"]); st = C.any(1); dy = np.interp(fr, fr[st], low[st]) if st.any() else low; dy = np.maximum(gauss(dy, 4), 0) + np.minimum(gauss(np.minimum(dy, 0), 2), 0); P[..., 1] -= dy[:, None]; root[:, 1] -= dy
    for a in "LR":
        f = I[f"foot_{a}"]; A = P[:, f].copy(); T = A.copy(); W = np.zeros(N)
        c = C[:, "LR".index(a)].copy(); r = runs(c, 3)
        for i, j in r:
            m = (i + j) // 2; q = A[max(i, m - 1):m + 2].mean(0); w = np.minimum(smooth(i - 7, i + 1, fr), 1 - smooth(j - 1, j + 8, fr)); k = w > W; W = np.where(k, w, W); T[k] = q; T[k, 1] = A[k, 1]
        mn = np.maximum(rig.ankle * .92, rig.toe * .95 - (P[:, I[f"toe2_1_{a}"], 1] - A[:, 1])); T[:, 1] = np.maximum(T[:, 1], mn); tg[a] = (T, np.where(A[:, 1] < mn, 1., W), W)      # ni tobillo ni puntera bajo el césped
    # la pelvis baja lo justo si una pierna no alcanza su apoyo
    need = np.zeros(N)
    for a in "LR":
        T, w, _ = tg[a]; h = P[:, I[f"upperleg01_{a}"]]; L = (np.linalg.norm(rig.off[I[f"lowerleg01_{a}"]]) + np.linalg.norm(rig.off[I[f"foot_{a}"]])) * .992; hz = np.linalg.norm((T - h)[:, [0, 2]], axis=1); mx = np.sqrt(np.maximum(L * L - np.minimum(hz, L * .8) ** 2, 0)); need = np.maximum(need, w * np.maximum(0, h[:, 1] - T[:, 1] - mx))
    drop = np.minimum(gauss(np.array([need[max(0, i - 3):i + 4].max() for i in range(N)]), 3), .14); root[:, 1] -= drop; P[..., 1] -= drop[:, None]
    touches = []
    if tr["dribble"]: touches = pick_touches(rig, X, Z, ya, P, plan, tg)
    for lim, sg in ((26., .8), (28., .6), (30., .5)):            # ajuste → suavizado; cada vuelta corrige menos
        for a in "LR":
            f, t = P[:, I[f"foot_{a}"], 1], P[:, I[f"toe2_1_{a}"], 1]; mn = np.maximum(rig.ankle * .9, rig.toe * .9 - (t - f)); T = tg[a][0].copy(); T[:, 1] = np.maximum(T[:, 1], mn); sink = smooth(0, .02, gauss(np.maximum(mn - f, 0), 1)); G = leg_ik(rig, G, P, a, T, np.maximum(tg[a][1], sink))
        L = calm(to_local(G), lim, sg); G, P = rig.fk(L, root)
    lowest = np.minimum.reduce([P[:, I[f"toe2_1_{a}"], 1] - rig.toe * .85 for a in "LR"] + [P[:, I[f"foot_{a}"], 1] - rig.ankle * .8 for a in "LR"]); up = np.maximum(0, -lowest); up = np.maximum(gauss(np.array([up[max(0, i - 2):i + 3].max() for i in range(N)]), 2), up); root[:, 1] += up; G, P2 = rig.fk(L, root)
    for q in touches:                                            # el balón, justo donde ha llegado la bota
        i = int(round((q["t"] - plan["t0"]) * FPS)); toe = P2[i, I[f"toe2_1_{q['foot']}"]]; q["x"] = round(float(toe[0] + np.sin(ya[i]) * .17), 3); q["z"] = round(float(toe[2] + np.cos(ya[i]) * .17), 3)
    inv = qy(-ya); L[:, 0] = qm(inv, G[:, 0]); d = root.copy(); d[:, 0] -= X; d[:, 2] -= Z
    for a in "LR":
        k = tg[a][2] > .97; v = np.linalg.norm(np.diff(P2[:, I[f"foot_{a}"]][:, [0, 2]], axis=0), axis=1) * FPS; slip.append(v[k[1:] & k[:-1]].mean() if k.any() else 0)
    return L, qr(inv, d), touches, max(slip)


def pick_touches(rig, X, Z, ya, P, plan, tg):
    """Para cada toque previsto busca el instante real en que esa bota va por delante, baja y cerca del balón, y ajusta el pie milimétricamente."""
    N = len(X); fr = np.arange(N); f_ = np.stack([np.sin(ya), 0 * ya, np.cos(ya)], 1); l_ = np.stack([np.cos(ya), 0 * ya, -np.sin(ya)], 1); hip = np.stack([X, 0 * X, Z], 1); out = []; last = -99
    for p in plan["touches"]:
        c = (p["t"] - plan["t0"]) * FPS; best = None
        for a in ("LR" if p.get("any") else p["foot"]):
            toe = P[:, I[f"toe2_1_{a}"]]; rel = toe - hip; ah = (rel * f_).sum(1); sp = np.linalg.norm(np.gradient(toe, axis=0), axis=1) * FPS; w = p.get("win", .24) * FPS
            sc = ah * 2.2 - np.maximum(0, toe[:, 1] - .12) * 5 - ((fr - c) / FPS) ** 2 * 6 + (sp > 1.5) * .25 + (a == p["foot"]) * .3; sc = np.where((abs(fr - c) <= w) & (fr > last + 11), sc, -99); i = int(sc.argmax())
            if sc[i] > -90 and (best is None or sc[i] > best[0]): best = (sc[i], i, a)
        if best is None: print("  sin toque", p["t"]); continue
        _, i, a = best; toe = P[i, I[f"toe2_1_{a}"]]; ank = P[i, I[f"foot_{a}"]]; ball = toe + f_[i] * .17; ball[1] = .11; rel = ball - hip[i]; ah = np.clip(rel @ f_[i], .42, .80); sd = np.clip(rel @ l_[i], -.24, .24); ball = hip[i] + f_[i] * ah + l_[i] * sd; ball[1] = .11
        tt = ball - f_[i] * .17 - toe; tt[1] = np.clip(.075 - toe[1], -.4, .12); goal = ank + tt; T, w, W = tg[a]; k = np.minimum(smooth(i - 11, i - 1, fr), 1 - smooth(i + 1, i + 11, fr)); on = k > 0
        T[on] = T[on] * (1 - k[on, None]) + (P[on, I[f"foot_{a}"]] + (goal - ank)) * k[on, None] if w[on].max() > .05 else P[on, I[f"foot_{a}"]] + (goal - ank); T[on, 1] = np.maximum(T[on, 1], rig.ankle * .9); w[on] = np.maximum(w[on], k[on]); last = i
        out.append(dict(t=round(plan["t0"] + i / FPS, 4), foot=a, x=round(float(ball[0]), 3), z=round(float(ball[2]), 3), plan=p["t"], adj=round(float(np.linalg.norm(tt)), 2)))
    return out


def main():
    if len(sys.argv) > 1: database(sys.argv[1])
    plan = json.loads((LIB / "mocap" / "tracks.json").read_text()); D = features(); rigs = {}; blobs = []; meta = {}; off = 0; touches = []; bones = [b for b in B]
    for k, tr in plan["actors"].items():
        rig = rigs.setdefault(tr["model"], Rig(tr["model"])); Q, H, C, jumps, used = match(D, tr); L, h, tc, slip = finish(rig, tr, Q, H, C, plan); touches = tc or touches; L = L[::2]; h = h[::2]
        L = np.stack([L[..., 0], -L[..., 2], L[..., 1], L[..., 3]], -1); L[:, 0] = qm(L0 := np.stack([L[:, 0, 0], L[:, 0, 2], -L[:, 0, 1], L[:, 0, 3]], -1), np.broadcast_to(np.array([-.5 ** .5, 0, 0, .5 ** .5]), L0.shape))      # los huesos del GLB usan los ejes de Blender
        for i in range(1, len(L)): L[i] = np.where((L[i] * L[i - 1]).sum(-1, keepdims=True) < 0, -L[i], L[i])
        a = np.concatenate([np.round(L.reshape(len(L), -1) * 32767), np.round(h * 10000)], 1).astype("<i2"); blobs.append(a.tobytes()); meta[k] = off; off += a.size
        top = sorted(used.items(), key=lambda q: -q[1])[:5]; print(f"{k:12s} saltos {jumps:3d}  deslizamiento de apoyo {slip:.2f} m/s ", " ".join(f"{a}:{b}" for a, b in top))
    (LIB / "animations" / "messi_getafe_motion.bin").write_bytes(b"".join(blobs)); (LIB / "animations" / "messi_getafe_motion.json").write_text(json.dumps(dict(hz=FPS // 2, t0=plan["t0"], frames=(plan["n"] + 1) // 2, bones=bones, offsets=meta, touches=touches), separators=(",", ":")))
    print("toques:", *(f"{q['t']:.2f}{q['foot']}({q['adj']})" for q in touches)); print("bytes", off * 2)


if __name__ == "__main__":
    main()
