"""Lector BVH (numpy puro) para las capturas de CMU en la conversión de B. Hahne: fotograma 0 = pose en T mirando a +Z."""
import numpy as np

IN = .0254 / .45          # unidades CMU → metros (escala 0,45 pulgadas)


def _rot(ax, a):
    c, s = np.cos(a), np.sin(a); R = np.zeros(a.shape + (3, 3)); i, j, k = {"X": (0, 1, 2), "Y": (1, 2, 0), "Z": (2, 0, 1)}[ax]
    R[..., i, i] = 1; R[..., j, j] = c; R[..., k, k] = c; R[..., j, k] = -s; R[..., k, j] = s; return R


def load(path, fps=60):
    """→ nombres, rotaciones mundo (F,J,3,3), posiciones mundo (F,J,3) en metros, a `fps`; [0] es la pose en T."""
    L = open(path).read().split("\n"); names, par, off, ch, st = [], [], [], [], []; i = 0; cur = -1
    while not L[i].startswith("MOTION"):
        w = L[i].split(); i += 1
        if not w: continue
        if w[0] in ("ROOT", "JOINT"): names.append(w[1]); par.append(st[-1] if st else -1); off.append(None); ch.append([]); cur = len(names) - 1
        elif w[0] == "End": cur = -1
        elif w[0] == "{": st.append(cur if cur >= 0 else -2)
        elif w[0] == "}": st.pop()
        elif w[0] == "OFFSET" and cur >= 0 and off[cur] is None: off[cur] = [float(v) for v in w[1:4]]
        elif w[0] == "CHANNELS": ch[cur] = w[2:]
    n = int(L[i + 1].split()[1]); dt = float(L[i + 2].split()[2]); D = np.array([[float(v) for v in l.split()] for l in L[i + 3:i + 3 + n] if l.strip()])
    step = max(1, round(1 / fps / dt)); D = np.concatenate([D[:1], D[1::step]]); F = len(D); J = len(names); R = np.zeros((F, J, 3, 3)); P = np.zeros((F, J, 3)); c = 0
    for j in range(J):
        r = np.broadcast_to(np.eye(3), (F, 3, 3)); t = np.tile(np.array(off[j]), (F, 1))
        for q in ch[j]:
            v = D[:, c]; c += 1
            if q.endswith("position"): t = t.copy(); t[:, "XYZ".index(q[0])] = v + (0 if par[j] < 0 else off[j]["XYZ".index(q[0])]) * (par[j] >= 0)
            else: r = r @ _rot(q[0], np.radians(v))
        if par[j] < 0: R[:, j] = r; P[:, j] = t
        else: R[:, j] = R[:, par[j]] @ r; P[:, j] = P[:, par[j]] + np.einsum("fab,fb->fa", R[:, par[j]], t)
    return names, R, P * IN, 1 / (dt * step)
