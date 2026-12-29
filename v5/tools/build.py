"""Escena de la prova de 5 s: arrencada, retall a Paredes i túnel a Nacho. Ús: python v5/tools/build.py"""
import subprocess
from perform import *
X0, Z0, T = -12., 27., 5.6; G_ = "getafe_defenders_2007/"
def tint(S): return None
def make(id, model, segs, pos=(0, 0), yaw=0., low=0., touches=()):
    rig = Rig(model); S = sequence(rig, model, segs, T, pos, np.radians(yaw)); S = arms(rig, S) if id == "messi" else S; S = bank(rig, posture(rig, S, lean=9. if id == "messi" else 0.)); return rig, S
TS = "mx:Two_Cycle_Sprint"                                # k = gambada (1 = la capturada), lo = maluc més baix, r = cadència
MESSI = [dict(c="mx:Dribble", r=1.42, k=.8, lo=.055, a=.1, b=1.2), dict(c="mx:Sprint_Turn", m=True, r=1.12, k=.74, lo=.07, a=.15, b=.85, win=.2, steer=22), dict(c=TS + "*5", r=1.18, k=.66, lo=.055, a=.4, b=1.2, win=.3),
         dict(c=TS + "*5", r=1.18, k=.7, lo=.055, a=.4, b=1.65, win=.3, wave=26), dict(c=TS + "*5", r=1.2, k=.84, lo=.045, a=.5, b=5.0, win=.3, steer=-60)]
# quines passes esquerres toquen la pilota
TOUCH = [0, 1, 2, 3, 4, 6, 9, 11]; NUTMEG = 4; R_BALL = .11; ROLL = .55


def pick(rig, S):
    """Instant exacte en què la bota va més avançada i baixa a prop de cada toc previst."""
    v = np.gradient(gauss(S["root"], 8), axis=0) * HZ; tr = np.arctan2(v[:, 0], v[:, 2]); f = np.stack([np.sin(tr), 0 * tr, np.cos(tr)], 1); out = []
    F = fwd(S)
    for t, a in ((F[k] / HZ, "L") for k in TOUCH if k < len(F)):
        toe = S["P"][:, I[f"toe2_1_{a}"]]; ah = ((toe - S["root"]) * f).sum(1); c = int(t * HZ); w = range(max(PUSH + 2, c - 18), min(len(toe) - 1, c + 19)); i = max(w, key=lambda i: ah[i] - 1.2 * max(0, toe[i, 1] - .10) - .3 * abs(i - c) / HZ); out.append(dict(i=i, foot=a, d=[0., min(0, .092 - toe[i, 1]), 0.], f=f[i]))
    return out
PUSH = 5                                                  # 120es de segon que la bota acompanya la pilota
def fwd(S): v = np.gradient(gauss(S["root"], 8), axis=0) * HZ; tr = np.arctan2(v[:, 0], v[:, 2]); f = np.stack([np.sin(tr), 0 * tr, np.cos(tr)], 1); a = ((S["P"][:, I["toe2_1_L"]] - S["root"]) * f).sum(1); return [i for i in range(8, len(a) - 8) if a[i] == a[i - 8:i + 9].max() and a[i] > .25]
def ball_path(S, tc):
    """La bota atrapa la pilota, l'acompanya un instant i la deixa anar; roda frenant-se per la gespa fins al toc següent."""
    n = len(S["P"]); L = []
    for c in tc:
        a = c["foot"]; g = S["G"][c["i"], I[f"foot_{a}"]]; d = qr(g, np.array([0, 0, 1.])); d[1] = 0; d /= np.linalg.norm(d); d = d * .6 + c["f"] * .4; d /= np.linalg.norm(d); toe = S["P"][c["i"] - PUSH:c["i"] + 1, I[f"toe2_1_{a}"]]; L.append((c["i"], toe[:, [0, 2]] + d[[0, 2]] * (R_BALL + .072 - np.array(c.get("gap", [0] * (PUSH + 1)))[:, None])))
    B_ = np.zeros((n, 3)); B_[:, 1] = R_BALL; k = ROLL
    for j, (i, q) in enumerate(L):
        B_[i - PUSH:i + 1, [0, 2]] = q[:min(PUSH + 1, n - i + PUSH)]; p = q[-1]
        if j + 1 < len(L): i2, p2 = L[j + 1][0] - PUSH, L[j + 1][1][0]
        else: i2 = n + 39; p2 = p + (p - L[j - 1][1][-1]) / (i - L[j - 1][0]) * (i2 - i) * 1.05
        m = min(i2, n); u = (np.arange(i, m) - i) / HZ; D = (i2 - i) / HZ; e = (1 - np.exp(-k * u)) / (1 - np.exp(-k * D)); B_[i:m, 0] = p[0] + (p2[0] - p[0]) * e; B_[i:m, 2] = p[1] + (p2[1] - p[1]) * e; v = np.linalg.norm(p2 - p) / D
        hop = min(.05, .006 * v); tb = .16; B_[i:m, 1] += np.where(u < tb, hop * 4 * u / tb * (1 - u / tb), 0) + np.where((u >= tb) & (u < tb + .09), hop * .3 * 4 * (u - tb) / .09 * (1 - (u - tb) / .09), 0)
    i, p = L[0][0] - PUSH, L[0][1][0]; p1 = np.array([p[0] + .12, p[1] - .42]); u = np.arange(0, i) / i; B_[:i, 0] = p1[0] + (p[0] - p1[0]) * (1 - (1 - u) ** 1.25); B_[:i, 2] = p1[1] + (p[1] - p1[1]) * (1 - (1 - u) ** 1.25)      # la pilota li arriba morint-se
    return B_, [(i, q[-1]) for i, q in L]


def nutmeg(P, MP, ball, rng, t0, n=9000):
    """Col·loca Nacho perquè la pilota li passi neta entre els peus, de cara a Messi i sense tocar-lo."""
    best = (1e9,); N = len(MP); fl, fr_ = P[:, I["toe2_1_L"]], P[:, I["toe2_1_R"]]; sep = np.hypot(*(fl - fr_)[:, [0, 2]].T); ank = np.hypot(*(P[:, I["foot_L"]] - P[:, I["foot_R"]])[:, [0, 2]].T)
    for q in range(n):
        i = int((t0 + rng.uniform(.10, .30)) * HZ); j = int(rng.uniform(1.5, 4.) * HZ)
        if ank[j] < .42: continue
        v = ball[i + 2] - ball[i - 2]; b = np.arctan2(v[0], v[2]); d = P[j, I["foot_L"]] - P[j, I["foot_R"]]; ang = b - np.pi / 2 - np.arctan2(d[0], d[2]) + np.radians(rng.uniform(-35, 35)) + np.pi * (rng.random() < .5); y = qy(ang); mid = (P[j, I["foot_L"]] + P[j, I["foot_R"]]) / 2 * [1, 0, 1]; at = ball[i] * [1, 0, 1] + np.array([rng.uniform(-.06, .06), 0, rng.uniform(-.06, .06)]); kk = np.clip(np.arange(0, N, 4) + j - i, 0, len(P) - 1); W = qr(y, P[kk] - mid) + at
        a = P[max(0, j - 14)]; hx = np.cross(a[I["upperleg01_L"]] - a[I["upperleg01_R"]], [0, 1., 0]); h = qr(y, hx / np.linalg.norm(hx)); face = -(h[0] * v[0] + h[2] * v[2]) / np.hypot(v[0], v[2]); c = max(0, .45 - face) * 3 + max(0, i - j) / HZ * .6; frm = (qr(y, P[max(0, j - 72), 0] - mid) + at - ball[i]) @ np.array([.05, 0, -1.]); c += 3 * max(0, frm + .5)      # arriba des del fons, no des de davant de la càmera
        if c > best[0]: continue
        gb = ball_gap(W, ball[::4]).min(); gm = gap(W, MP[::4]).min(); c += max(0, .05 - gb) * 60 + max(0, .10 - gm) * 40 + max(0, gm - .35) * 2
        if c < best[0]: best = (c, j - i, ang, mid, at, gm, gb, i / HZ, float(ank[j]), float(face))
    print(f"  túnel a nacho: cost {best[0]:.2f}, passa als {best[7]:.2f}s, peus separats {best[8]*100:.0f} cm, pilota a {best[6]*100:.1f} cm de les botes, cos de Messi a {best[5]*100:.0f} cm, de cara {best[9]:.2f}"); return best


LIMB = [("upperleg01_L", "lowerleg01_L", .085), ("lowerleg01_L", "foot_L", .06), ("foot_L", "toe2_1_L", .045), ("upperleg01_R", "lowerleg01_R", .085), ("lowerleg01_R", "foot_R", .06), ("foot_R", "toe2_1_R", .045), ("root", "spine01", .14), ("spine01", "head", .11), ("upperarm01_L", "lowerarm01_L", .05), ("lowerarm01_L", "wrist_L", .045), ("upperarm01_R", "lowerarm01_R", .05), ("lowerarm01_R", "wrist_R", .045)]
def caps(P): u = np.array([0, .33, .67, 1.])[None, None, :, None]; a = np.stack([P[:, I[x]] for x, _, _ in LIMB], 1)[:, :, None]; b = np.stack([P[:, I[y]] for _, y, _ in LIMB], 1)[:, :, None]; p = a + (b - a) * u; r = np.repeat(np.array([r for *_, r in LIMB])[:, None], 4, 1); return p.reshape(len(P), -1, 3), r.ravel()
def gap(A, B_, step=1):
    pa, ra = caps(A[::step]); pb, rb = caps(B_[::step]); d = np.linalg.norm(pa[:, :, None] - pb[:, None], axis=-1) - ra[None, :, None] - rb[None, None]; return d.min((1, 2))
def ball_gap(A, ball, step=1): p, r = caps(A[::step]); return (np.linalg.norm(p - ball[::step, None], axis=-1) - r).min(1) - R_BALL


def place(P, MP, ball, key, rng, want, n=2500):
    """Prova posicions, girs i retards rígids del defensa sencer; tria el que pressiona més de prop sense tocar ni Messi ni la pilota."""
    best = (1e9,); N = len(MP); t0, off, ya, near = want; M0 = MP[int(t0 * HZ), 0]
    for q in range(n):
        dt = int(rng.uniform(-.25, .25) * HZ); ang = np.radians(ya + rng.uniform(-35, 35)); i = int(t0 * HZ); y = qy(ang); o = P[np.clip(i + dt, 0, len(P) - 1), 0] * [1, 0, 1]; at = M0 * [1, 0, 1] + np.array([off[0] + rng.uniform(-.7, .7), 0, off[1] + rng.uniform(-.7, .7)]); k = np.clip(np.arange(0, N, 6) + dt, 0, len(P) - 1); W = qr(y, P[k] - o) + at
        rd = np.hypot(*(W[:, 0] - MP[::6, 0])[:, [0, 2]].T); c = abs(rd.min() - near) * 3 + abs(np.argmin(rd) * 6 / HZ - t0) * 1.5
        if c > best[0]: continue
        g = gap(W, MP[::6]).min(); b = ball_gap(W, ball[::6]).min(); c += max(0, .06 - g) * 40 + max(0, .05 - b) * 40 + .004 * abs(np.degrees(ang) - ya)
        if c < best[0]: best = (c, dt, ang, o, at, g, b, rd.min())
    print(f"  {key}: cost {best[0]:.2f} retard {best[1]/HZ:.2f}s gir {np.degrees(best[2]):.0f}° separació mínima de cossos {best[5]*100:.0f} cm, amb la pilota {best[6]*100:.0f} cm, malucs a {best[7]:.2f} m"); return best


def shift(S, dt, n):
    """Avança o retarda el jugador; fora de rang es queda la primera o l'última postura."""
    k = np.clip(np.arange(n) + dt, 0, len(S["q"]) - 1); return dict(S, q=S["q"][k].copy(), root=S["root"][k].copy(), con=S["con"][k])
def main():
    n = int(T * HZ) + 1; rig, S = make("messi", "messi_2007", MESSI, (X0, Z0), 90); S0 = plant(rig, S); tc = pick(rig, S0); S1 = plant(rig, S, 0, tc); ball, pts = ball_path(S1, tc); report("messi", rig, S1); A = {"messi": ("messi_2007", rig, S1)}; MP = S1["P"]; n = len(MP)
    for c, (i, p) in zip(tc, pts): j = min(n - 1, i + 2); print(f"  toc {i/HZ:.2f}s {c['foot']} bota-pilota {ball_gap(MP[i:i+1], ball[i:i+1])[0]*100:.1f} cm")
    lead = np.hypot(*(ball - S1["root"])[:, [0, 2]].T); print("  peu esquerre endavant:", [round(i / HZ, 2) for i in fwd(S0)]); print("  pilota per davant del maluc (m):", [round(float(x), 2) for x in lead[::18]]); w = np.ones(n, bool)
    for i, _ in pts: w[max(0, i - 9):i + 6] = False
    g = ball_gap(MP, ball); print("  separació mínima pilota-Messi fora dels tocs:", round(g[w].min() * 100, 1), "cm @", round(np.flatnonzero(w)[g[w].argmin()] / HZ, 2)); rng = np.random.default_rng(7)
    D = {
        "paredes": (G_ + "paredes", [[dict(c="102_23", r=1.0, a=.9, b=2.15), dict(c="mx:Change_Direction", m=m, r=1.15, a=.85, b=1.7, win=.3, al="h"), dict(c=TS + "*5", a=.35, b=4.9, win=.3, r=.92, span=(0, .28))] for m in (False, True)], (1.17, (.9, .5), 270, 1.0)),
        "nacho": (G_ + "nacho", [[dict(c=TS + "*5", a=.4, b=2.6, k=.8, r=.95), dict(c="mx:Change_Direction", m=m, r=1.12, a=.1, b=1.75, win=.25), dict(c=TS + "*7", a=.35, b=7, win=.3, r=.98, span=(0, .2))] for m in (False, True)], None),
    }
    for k, (model, segs, want) in D.items():
        best = None
        for sg in segs:                                       # prova cada gir i es queda el que l'encara cap a Messi en la persecució
            rg, s = make(k, model, sg); p0 = plant(rg, s); h = np.degrees(head(p0["G"][:, 0])); b = nutmeg(p0["P"], MP, ball, np.random.default_rng(7), pts[NUTMEG][0] / HZ, 5000) if k == "nacho" else place(p0["P"], MP, ball, k, np.random.default_rng(7), (want[0], want[1], want[2] - h[min(len(h) - 1, int(want[0] * HZ))], want[3]), 1500)
            if len(b) < 5: continue
            u, w = (int(np.clip(x * HZ + b[1], 0, len(h) - 1)) for x in (4.6, 3.4)); w = qr(qy(b[2]), p0["P"][w, 0] - b[3]) + b[4]; d = MP[int(4.4 * HZ), 0] - w; er = (np.degrees(np.arctan2(d[0], d[2])) - h[u] - np.degrees(b[2]) + 180) % 360 - 180; st = float(np.clip(er, -135, 135)); c = b[0] + abs(er) / 90 + .3 * sum(s["seams"])
            print(f"    {k} m={sg[1]['m']}: cost {b[0]:.2f}, gir de persecució {st:.0f}°, costures {s['seams']} → {c:.2f}"); sg[-1]["steer"] = st; rg, s = make(k, model, sg)
            if best is None or c < best[0]: best = (c, rg, s, b)
        _, rg, s, b = best; s = shift(s, b[1], n); y = qy(b[2]); s["root"] = qr(y, s["root"] - b[3]) + b[4]; s["q"][:, 0] = qm(np.broadcast_to(y, (n, 4)), s["q"][:, 0]); s = plant(rg, s); report(k, rg, s); g = gap(s["P"], MP); print(f"  amb Messi: mínim {g.min()*100:.0f} cm als {g.argmin()/HZ:.2f}s; amb la pilota {ball_gap(s['P'], ball).min()*100:.0f} cm"); A[k] = (model, rg, s)
    g = gap(A["paredes"][2]["P"], A["nacho"][2]["P"]); print("  paredes-nacho:", round(g.min() * 100), "cm")
    run = lambda c, r, k: [dict(c=c, r=r, a=.2, b=.75)] * k
    for k, model, segs, pos, ya in (("belenguer", G_ + "belenguer", run("127_08", .95, 9), (12, 27.5), 90), ("zambrotta", "zambrotta_2007", run("127_08", 1.05, 9), (-19, 31.2), 90), ("linier", "referee_2007/assistant_1", run("127_08", .95, 9), (-6, 35.3), 90), ("xavi", "xavi_2007", run("127_08", 1.0, 9), (-17, 26.4), 90)):
        rg, s = make(k, model, segs, pos, ya); s = plant(rg, s); report(k, rg, s); A[k] = (model, rg, s)
    export(A, ball, tc, pts, n)
    for _ in range(3):                                    # contacte exacte amb la malla de la bota, fotograma a fotograma
        for c, g in zip(tc, json.loads(subprocess.run([sys.executable, str(Path(__file__).parent / "check.py"), "gaps"], capture_output=True, text=True, check=True).stdout)): c["gap"] = [a + b for a, b in zip(c.get("gap", [0] * (PUSH + 1)), g)]
        ball, pts = ball_path(S1, tc); export(A, ball, tc, pts, n)



def export(A, ball, tc, pts, n):
    blob = []; meta = {}; off = 0
    for k, (model, rig, s) in A.items():
        m = min(n, len(s["q"])); idx = np.minimum(np.arange(n), m - 1); G = s["G"][idx, 0]; root = s["root"][idx]; L = s["q"][idx].copy(); ya = gauss(head(G), 10); x = np.stack([gauss(root[:, 0], 10), gauss(root[:, 2], 10)], 1); inv = qy(-ya); L[:, 0] = qm(inv, G); d = root.copy(); d[:, 0] -= x[:, 0]; d[:, 2] -= x[:, 1]; d = qr(inv, d)
        L = np.stack([L[..., 0], -L[..., 2], L[..., 1], L[..., 3]], -1); r0 = np.stack([L[:, 0, 0], L[:, 0, 2], -L[:, 0, 1], L[:, 0, 3]], -1); L[:, 0] = qm(r0, np.broadcast_to(np.array([-.5 ** .5, 0, 0, .5 ** .5]), r0.shape))
        for i in range(1, n): L[i] = np.where((L[i] * L[i - 1]).sum(-1, keepdims=True) < 0, -L[i], L[i])
        a = np.concatenate([L.reshape(n, -1), d], 1).astype("<f4"); blob.append(a.tobytes()); sp = s["sp"]; steps = sorted((i, a_) for a_ in "LR" for i, j in s["pl"][a_] if i > 0)
        dig = [dict(t=round(i / HZ, 3), foot=a_, x=round(float(s["P"][min(i + 2, m - 1), I[f"toe2_1_{a_}"], 0]), 3), z=round(float(s["P"][min(i + 2, m - 1), I[f"toe2_1_{a_}"], 2]), 3), v=round(float(sp[min(i, m - 1)]), 1)) for i, a_ in steps]
        meta[k] = dict(model=model, **(dict(body=rig.body) if rig.body else {}), offset=off, steps=dig, track=[[round(float(v), 4) for v in r] for r in np.concatenate([x, ya[:, None]], 1)]); off += a.size
    OUT.mkdir(exist_ok=True); (OUT / "performance.bin").write_bytes(b"".join(blob)); (OUT / "performance.json").write_text(json.dumps(dict(hz=HZ, frames=n, bones=B, actors=meta, touches=[dict(t=round(c["i"] / HZ, 4), foot=c["foot"], x=round(float(p[0]), 3), z=round(float(p[1]), 3)) for c, (_, p) in zip(tc, pts)], ball=[[round(float(v), 4) for v in b] for b in ball]), separators=(",", ":"))); print("exportat", n / HZ, "s", sum(map(len, blob)) // 1024, "KB")
if __name__ == "__main__": main()
