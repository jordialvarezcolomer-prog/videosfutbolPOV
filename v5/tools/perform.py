"""Interpretació v5: la captura mana. Poques captures llargues i contínues de CMU, enllaçades on les postures coincideixen;
la trajectòria surt del moviment capturat (no al revés), els recolzaments queden clavats a la gespa i la pilota va on la porta la bota.
Sortida: asset-library/v5/performance.(bin|json), a 120 Hz.
"""
import json, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / "asset-library" / "blender_scripts"))
import bvh
from motion_match import B, I, PAR, SWAP, Rig, qm, qc, qn, qr, qy, qax, nl, arc, gauss, retarget, to_local, runs, smooth
HZ = 120; OUT = ROOT / "asset-library" / "v5"
BODY = {"messi_2007": dict(leg=.94, arm=.96, head=[1.06, .97, 1.02])}      # Messi: cames curtes, cap una mica més gros i rodó
_Rig = Rig
class Rig(_Rig):
    """L'esquelet del personatge amb les seves proporcions: escala la cama i el braç sencers des del maluc i l'espatlla."""
    def __init__(s, model):
        super().__init__(model); s.body = BODY.get(model)
        if not s.body: return
        for top, k in (("upperleg01", s.body["leg"]), ("upperarm01", s.body["arm"])):
            for a in "LR":
                o = s.J[I[f"{top}_{a}"]].copy()
                for b in dict(upperleg01=("lowerleg01", "foot", "toe2_1"), upperarm01=("lowerarm01", "wrist"))[top]: j = I[f"{b}_{a}"]; s.J[j] = o + (s.J[j] - o) * k; s.off[j] = s.off[j] * k
        s.J[:, 1] -= _Rig(model).J[I["upperleg01_L"], 1] * (1 - s.body["leg"]); s.hip = s.J[0, 1]; s.ankle = s.J[I["foot_L"], 1]; s.toe = s.J[I["toe2_1_L"], 1]
_c = {}
def raw(clip, rig, key):
    if (clip, key) not in _c:
        if clip.startswith("mx:"):                          # Mixamo: 60 fps → 120 per interpolació
            nm, _, rep = clip[3:].partition("*"); z = np.load(ROOT / "asset-library" / "mocap" / "mixamo" / f"{nm}.npz"); q, r = retarget([dict(Spine="LowerBack", Spine1="Spine", Spine2="Spine1").get(str(n), str(n)) for n in z["names"]], z["R"].astype(float), z["P"].astype(float), rig); q = qn(q); x = np.arange(2 * len(q) - 1) / 2
            if rep:                                         # cicle tancat: es repeteix sense costura
                m = len(q) - 1; k = np.arange(m * int(rep) + 1); d = r[-1] - r[0]; r = r[k % m] + (k // m)[:, None] * d * [1, 0, 1]; q = q[k % m].copy(); x = np.arange(2 * len(q) - 1) / 2
            for i in range(1, len(q)): q[i] = np.where((q[i] * q[i - 1]).sum(-1, keepdims=True) < 0, -q[i], q[i])
            k = np.minimum(x.astype(int), len(q) - 2); u = (x - k)[:, None]; q = nl(q[k], q[k + 1], u[..., None]); r = np.stack([gauss(np.interp(x, np.arange(len(r)), r[:, j]), 1.5) for j in range(3)], 1)
        else: names, R, P, _ = bvh.load(ROOT / "v5" / "bvh" / f"{clip}.bvh", HZ); q, r = retarget(names, R, P, rig)
        _c[clip, key] = (qn(q), r)
    return _c[clip, key]
def head(q0): f = qr(q0, np.array([0, 0, 1.])); return np.unwrap(np.arctan2(f[:, 0], f[:, 2]))
def clip(rig, key, c, m=False, r=1., k=1., lo=0.):
    """Captura reescalada en temps i, si cal, emmirallada, amb rumb, velocitat i recolzaments."""
    q, p = raw(c, rig, key)
    if m: q = q[:, SWAP] * np.array([1, -1, -1, 1.]); p = p * np.array([-1, 1, 1.])
    n = int((len(q) - 1) / r); x = np.arange(n) * r; i = x.astype(int); u = (x - i)[:, None]; q = nl(q[i], q[i + 1], u[..., None]); p = p[i] * (1 - u) + p[i + 1] * u
    if k != 1 or lo: q, p = compact(rig, q, p, k, lo)
    G, P = rig.fk(q, p); lo = min(np.percentile(P[:, I[f"toe2_1_{a}"], 1], 2) for a in "LR") - rig.toe; p = p - [0, lo, 0]; P = P - [0, lo, 0]
    v = np.gradient(np.stack([gauss(p[:, j], 5) for j in range(3)], 1), axis=0) * HZ; con = []
    for a in "LR":
        t = P[:, I[f"toe2_1_{a}"]]; s = np.hypot(*(np.gradient(np.stack([gauss(t[:, j], 1.5) for j in (0, 2)], 1), axis=0) * HZ).T); con.append((t[:, 1] < rig.toe + .055) & (s < 1.1 * r))
    return dict(q=q, p=p, P=P, v=v, h=head(q[:, 0]), sp=np.hypot(v[:, 0], v[:, 2]), con=np.stack(con, 1), n=n)
def compact(rig, q, p, k, lo):
    """Gambada curta: encongeix l'espai horitzontal al voltant de la pelvis (els recolzaments segueixen quiets) i abaixa el maluc."""
    G, P = rig.fk(q, p); p2 = p * [k, 1, k] - [0, lo, 0]; G2, P2 = rig.fk(q, p2); w = np.ones(len(q))
    for a in "LR": T = P[:, I[f"foot_{a}"]] * [k, 1, k]; G2 = ik(rig, G2, P2, a, T, w)
    return to_local(G2), p2
JT = [I[b] for b in ("foot_L", "foot_R", "toe2_1_L", "toe2_1_R", "lowerleg01_L", "lowerleg01_R", "wrist_L", "wrist_R", "spine01")]; JW = np.array([2, 2, 1.5, 1.5, 1.4, 1.4, .4, .4, 1.])
def frame_dir(c, i, al): return np.arctan2(c["v"][i, 0], c["v"][i, 2]) if al == "v" else c["h"][i]
def feat(c, i, al):
    y = qy(-frame_dir(c, i, al)); a = max(0, i - 2); b = min(c["n"] - 1, i + 2); loc = lambda k: c["P"][k, JT] - c["p"][k] * [1, 0, 1]
    return qr(y, loc(i)), qr(y, (loc(b) - loc(a)) * HZ / (b - a)), c["sp"][i]
def sequence(rig, key, segs, T, pos=(0, 0), yaw=0., fade=.2):
    """Enllaça les captures: busca al voltant de cada tall el parell de fotogrames més semblant (postura i velocitat) i fon 0,2 s."""
    C = [clip(rig, key, s["c"], s.get("m", False), s.get("r", 1.), s.get("k", 1.), s.get("lo", 0.)) for s in segs]; F = int(fade * HZ); segs = [dict(s, a=s["a"] / s.get("r", 1.), b=s["b"] / s.get("r", 1.)) for s in segs]; en = [int(segs[0]["a"] * HZ)]; ex = []; seams = []
    for k in range(len(segs) - 1):
        A, D, s, d = C[k], C[k + 1], segs[k], segs[k + 1]; al = d.get("al", "v"); w = int(d.get("win", .12) * HZ); best = (1e9,)
        for i in range(max(en[k] + F, int(s["b"] * HZ) - w), min(A["n"] - F - 2, int(s["b"] * HZ) + w)):
            fa = feat(A, i, al)
            for j in range(max(2, int(d["a"] * HZ) - w), min(D["n"] - F - 2, int(d["a"] * HZ) + w)):
                fb = feat(D, j, al); c = (((fa[0] - fb[0]) ** 2).sum(1) * JW).sum() + .012 * (((fa[1] - fb[1]) ** 2).sum(1) * JW).sum() + .05 * (fa[2] - fb[2]) ** 2
                if c < best[0]: best = (c, i, j)
        if len(best) < 3: raise SystemExit(f"{key}: sense enllaç {s['c']} → {d['c']}")
        ex.append(best[1]); en.append(best[2]); seams.append(round(float(best[0]), 2))
    ex.append(C[-1]["n"] - 2); Q = []; V = []; H = []; K = []; psi = yaw - frame_dir(C[0], en[0], segs[0].get("al", "h")); marks = []
    prev = None
    for k, c in enumerate(C):
        if k: psi = psi + frame_dir(C[k - 1], ex[k - 1], segs[k].get("al", "v")) - frame_dir(c, en[k], segs[k].get("al", "v")) + np.radians(segs[k].get("turn", 0))
        a, b = en[k], ex[k] + (F if k < len(C) - 1 else 0); b = min(b, c["n"] - 1); q = c["q"][a:b].copy(); uu = np.arange(b - a) / max(1, b - a); w0, w1 = segs[k].get("span", (0, 1)); st = np.radians(segs[k].get("steer", 0)) * smooth(w0, w1, uu) + np.radians(segs[k].get("wave", 0)) * np.sin(2 * np.pi * np.clip((uu - w0) / (w1 - w0), 0, 1)) ; y = qy(np.full(b - a, psi) + st); q[:, 0] = qm(y, q[:, 0]); v = qr(y, c["v_raw"][a:b] if "v_raw" in c else np.gradient(c["p"], axis=0)[a:b] * HZ); h = c["p"][a:b, 1]; con = c["con"][a:b].astype(float); marks.append(len(V))
        if prev is None: Q, V, H, K = list(q), list(v), list(h), list(con)
        else:
            f = min(F, len(V) - marks[-2] if len(marks) > 1 else F, len(q)); s0 = len(V) - f; marks[-1] = s0
            for i in range(f): w = smooth(0, 1, (i + 1) / (f + 1)); Q[s0 + i] = nl(Q[s0 + i], q[i], w); V[s0 + i] = V[s0 + i] * (1 - w) + v[i] * w; H[s0 + i] = H[s0 + i] * (1 - w) + h[i] * w; K[s0 + i] = K[s0 + i] * (1 - w) + con[i] * w
            Q += list(q[f:]); V += list(v[f:]); H += list(h[f:]); K += list(con[f:])
        prev = c; psi = psi + st[-1]
    Q, V, H, K = map(np.array, (Q, V, H, K)); n = int(T * HZ) + 1
    if len(Q) < n: print(key, "curta:", len(Q) / HZ, "s"); n = len(Q)
    Q, V, H, K = Q[:n], V[:n], H[:n], K[:n]; X = np.cumsum(V[:, [0, 2]], 0) / HZ; X = X - X[0] + np.array(pos); root = np.stack([X[:, 0], H, X[:, 1]], 1)
    return dict(q=qn(Q), root=root, con=K > .5, seams=seams, marks=[round(m / HZ, 2) for m in marks], cuts=[(s["c"], round(en[i] / HZ, 2), round(ex[i] / HZ, 2)) for i, s in enumerate(segs)])


def calm(L, lim, names):
    """Suavitza només els trams on una articulació supera la velocitat humana."""
    for i in range(1, len(L)): L[i] = np.where((L[i] * L[i - 1]).sum(-1, keepdims=True) < 0, -L[i], L[i])
    for b in names:
        for _ in range(8):
            v = 2 * np.arccos(np.clip(np.abs((L[1:, b] * L[:-1, b]).sum(-1)), 0, 1)) * HZ; bad = np.zeros(len(L)); bad[1:] = v > lim; bad[:-1] = np.maximum(bad[:-1], v > lim)
            if not bad.any(): break
            w = np.clip(gauss(np.array([bad[max(0, i - 6):i + 7].max() for i in range(len(L))]), 3), 0, 1)[:, None]; L[:, b] = qn(L[:, b] * (1 - w) + gauss(L[:, b], 4) * w)
    return L
ARM = [i for i, b in enumerate(B) if b[:4] in ("clav", "uppe", "lowe", "wris") and "leg" not in b]; LEG = [i for i, b in enumerate(B) if "leg" in b or b.startswith("foot")]
def posture(rig, S, keep=18., k=.45, look=14., lean=0.):
    """Tronc: respecta la inclinació capturada fins a `keep` graus i en comprimeix l'excés; el cap mira endavant i avall, no al melic."""
    q = calm(S["q"].copy(), 20, ARM); q = calm(q, 24, LEG); G, P = rig.fk(q, S["root"]); y = head(q[:, 0]); y = gauss(y, 6); f = np.stack([np.sin(y), 0 * y, np.cos(y)], 1); side = np.stack([np.cos(y), 0 * y, -np.sin(y)], 1); t = P[:, I["neck01"]] - P[:, 0]; th = np.degrees(np.arctan2((t * f).sum(1), t[:, 1])); want = np.where(th > keep, keep + (th - keep) * k, th) + lean * smooth(26, 16, th); d = np.radians(gauss(th - want, 5)); S["trunk"] = want
    for b, w in (("spine04", .4), ("spine02", .35), ("spine01", .25)): j = I[b]; g = G[:, PAR[j]]; ax = qr(qc(g), side); q[:, j] = qm(qax(ax, -d * w), q[:, j]); G, P = rig.fk(q, S["root"])
    fw = qr(G[:, I["head"]], np.array([0, 0, 1.])); p = np.degrees(np.arctan2(-fw[:, 1], (fw * f).sum(1))); e = np.radians(gauss(p - (look + (p - look) * .25), 6))
    for b, w in (("neck01", .5), ("head", .5)): j = I[b]; g = G[:, PAR[j]]; q[:, j] = qm(qax(qr(qc(g), side), -e * w), q[:, j]); G, P = rig.fk(q, S["root"])
    return dict(S, q=q)


def arms(rig, S, w0=.6, w1=.3):
    """Braços de Messi: baixos i curts, colzes doblegats a la cintura; en conducció se separen una mica per equilibrar-se."""
    ref = clip(rig, "messi_2007", "mx:Two_Cycle_Sprint")["q"]; q = S["q"].copy(); sp = gauss(np.hypot(*np.gradient(S["root"][:, [0, 2]], axis=0).T) * HZ, 14); w = (w0 + (w1 - w0) * smooth(4.5, 6.3, sp))[:, None]
    for b in ARM:
        r = ref[:, b] * np.sign((ref[:, b] * ref[0, b]).sum(-1, keepdims=True)); m = qn(r.mean(0)); q[:, b] = nl(q[:, b], np.broadcast_to(m, q[:, b].shape), w)
    return dict(S, q=q)
def bank(rig, S, g=.55, lim=20.):
    """S'inclina cap a dins del gir segons la velocitat i el radi, com una moto: gira tot el cos al voltant del punt de suport."""
    r = S["root"]; v = np.gradient(gauss(r, 12), axis=0) * HZ; sp = np.hypot(v[:, 0], v[:, 2]); y = np.unwrap(np.arctan2(v[:, 0], v[:, 2])); w = gauss(np.gradient(y) * HZ, 10); a = np.radians(np.clip(np.degrees(np.arctan(sp * w / 9.81)) * g, -lim, lim)); ax = np.stack([np.sin(y), 0 * y, np.cos(y)], 1); R = qax(ax, -a); q = S["q"].copy(); q[:, 0] = qm(R, q[:, 0]); up = np.stack([0 * a, r[:, 1], 0 * a], 1); return dict(S, q=q, root=r * [1, 0, 1] + qr(R, up), bank=np.degrees(a))


def ik(rig, G, P, a, T, w):
    h, k, f = (I[f"{b}_{a}"] for b in ("upperleg01", "lowerleg01", "foot")); H, K, A = P[:, h], P[:, k], P[:, f]; T = A + (T - A) * w[:, None]; la, lb = np.linalg.norm(rig.off[k]), np.linalg.norm(rig.off[f]); v = T - H; d = np.linalg.norm(v, axis=1); dl = np.clip(d, .3, (la + lb) * .998); x = v / d[:, None]; T = H + x * dl[:, None]
    bend = K - (H + A) / 2; side = qr(G[:, h], np.array([1., 0, 0])); fw = np.cross(side, A - H); fw /= np.linalg.norm(fw, axis=1, keepdims=True); fw = fw * np.sign((fw * bend).sum(1, keepdims=True) + 1e-9); y = bend + fw * .03; y = y - (y * x).sum(1, keepdims=True) * x; y /= np.linalg.norm(y, axis=1, keepdims=True)
    ca = np.clip((la * la + dl * dl - lb * lb) / (2 * la * dl), -1, 1); K2 = H + (x * ca[:, None] + y * np.sqrt(1 - ca * ca)[:, None]) * la; G[:, h] = qm(arc(K - H, K2 - H), G[:, h]); G[:, k] = qm(arc(A - K, T - K2), G[:, k]); return G


def plant(rig, S, low=0., touches=()):
    """Clava la punta del peu mentre recolza, baixa la pelvis el que calgui i porta la bota a la pilota en cada toc."""
    q, root = S["q"].copy(), S["root"].copy(); n = len(q); root[:, 1] = gauss(root[:, 1], 5); fr = np.arange(n); sp = gauss(np.hypot(*np.gradient(root[:, [0, 2]], axis=0).T) * HZ, 10); root[:, 1] -= low * smooth(.8, 2.5, sp); G, P = rig.fk(q, root); tg = {}; S["pl"] = {}
    for a in "LR":
        t, f = P[:, I[f"toe2_1_{a}"]], P[:, I[f"foot_{a}"]]; off = np.zeros((n, 3)); W = np.zeros(n); D = np.zeros((n, 3)); S["pl"][a] = []
        for i, j in runs(S["con"][:, "LR".index(a)], 6):
            m = slice(i + (j - i) // 4, j - (j - i) // 4 + 1); piv = t[m].mean(0); piv[1] = rig.toe; w = np.minimum(smooth(i - 9, i, fr), 1 - smooth(j - 1, j + 9, fr)); k = w > W; d = piv - t
            e = np.clip(fr, i, j - 1); d = piv - t[e]; D[k] = np.where(((fr >= i) & (fr < j))[k, None], (piv - t)[k], d[k]); W = np.where(k, w, W); S["pl"][a].append((i, j))
        off = D * W[:, None]
        for c in touches:
            if c["foot"] != a: continue
            i = c["i"]; w = np.minimum(smooth(i - 16, i, fr), 1 - smooth(i + 1, i + 14, fr)); off += np.array(c["d"]) * w[:, None]
        T = f + off; toe_y = t[:, 1] + off[:, 1]; T[:, 1] += np.maximum(0, rig.toe * .96 + .022 * (1 - W) - toe_y); T[:, 1] = np.maximum(T[:, 1], rig.ankle * .93); tg[a] = T
    L = (np.linalg.norm(rig.off[I["lowerleg01_L"]]) + np.linalg.norm(rig.off[I["foot_L"]])) * .994; need = np.zeros(n)
    for a in "LR":
        h = P[:, I[f"upperleg01_{a}"]]; hz = np.hypot(*(tg[a] - h)[:, [0, 2]].T); need = np.maximum(need, h[:, 1] - tg[a][:, 1] - np.sqrt(np.maximum(L * L - np.minimum(hz, L * .9) ** 2, 0)))
    need = np.minimum(np.maximum(need, 0), .10); drop = gauss(np.array([need[max(0, i - 6):i + 7].max() for i in range(n)]), 5); root[:, 1] -= drop; P = P - np.stack([0 * drop, drop, 0 * drop], 1)[:, None]
    for a in "LR": G = ik(rig, G, P, a, tg[a], np.ones(n))
    L = to_local(G)
    # mentre recolza, la puntera queda plana
    for a in "LR":
        k = I[f"toe2_1_{a}"]; w = np.zeros(n)
        for i, j in S["pl"][a]: w = np.maximum(w, np.minimum(smooth(i - 4, i + 3, fr), 1 - smooth(j - 1, j + 6, fr)))
        f = qr(G[:, k], np.array([0, 0, 1.])); ya = np.arctan2(f[:, 0], f[:, 2]); L[:, k] = nl(L[:, k], qm(qc(G[:, I[f"foot_{a}"]]), qy(ya)), w[:, None])
    L = calm(L, 13, [I["toe2_1_L"], I["toe2_1_R"]]); G, P = rig.fk(L, root); return dict(S, q=L, root=root, G=G, P=P, sp=sp, drop=float(drop.max()))


def report(name, rig, S):
    P = S["P"]; out = []; n = len(P)
    for a in "LR":
        t = P[:, I[f"toe2_1_{a}"]]
        for i, j in S["pl"][a]:
            if j - i > 4: out.append(np.hypot(*(np.diff(t[i:j, [0, 2]], axis=0) * HZ).T).mean())
    L = S["q"]; w = 2 * np.arccos(np.clip(np.abs((L[1:] * L[:-1]).sum(-1)), 0, 1)) * HZ; acc = np.diff(w, axis=0) * HZ
    st = sorted(i for a in "LR" for i, j in S["pl"][a]); low = min(P[:, I[f"toe2_1_{a}"], 1].min() - rig.toe for a in "LR")
    print(f"{name:9s} {n/HZ:.1f}s v {S['sp'].min():.1f}-{S['sp'].max():.1f} m/s · passes {len(st)} ({len(st)/(n/HZ):.1f}/s) · llisca mitjana {np.mean(out):.3f} max {np.max(out):.3f} m/s · gir max {w.max():.0f} rad/s · pelvis baixa {S['drop']*100:.0f} cm · punta min {low*100:.1f} cm · costures {S['seams']} {S['marks'][1:]} {S['cuts']}")
