"""Camp Nou 2007 nocturno → stadiums/camp_nou_2007.glb (+ texturas de césped)

Coordenadas glTF: +X = ataque del Barça (portería del Getafe en x=+52.5), Y arriba, +Z = banda derecha.
Aquí (Blender, Z arriba): x igual, y = -z_glTF. Gradas simplificadas a partir de dimensiones aproximadas.
"""
import json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import build_character as bc, mhdata as mh
from kits import noise, FONT

OUT = mh.LIB / "stadiums"; L, W = 105.0, 68.0
rng = np.random.default_rng(1957)


def pitch_textures():
    """pitch_color: 4096x2688 cubriendo 113x74.2 m. grass_detail/normal: mosaico de 2 m."""
    w, h = 4096, 2688; mx, my = 113, 113 * h / w; k = w / mx
    x = (np.arange(w) + .5) / k - mx / 2; y = (np.arange(h) + .5) / k - my / 2
    a = np.empty((h, w, 3), np.float32); a[:] = (62, 88, 40)
    band = np.where(np.floor((x + 52.5) / 5.25).astype(int) % 2 == 0, 1.13, .87)
    band[(x < -52.5) | (x > 52.5)] = 1
    a *= band[None, :, None]
    a *= (1 + .10 * noise(h, w, 24, 16, 2) + .10 * noise(h, w, 160, 100, 4) + .10 * noise(h, w, 900, 600, 6))[..., None]
    wear = np.zeros((h, w), np.float32)
    X, Y = np.meshgrid(x, y)
    for gx in (-52.5, 52.5):
        wear += .55 * np.exp(-(((X - gx * .93) / 4) ** 2 + (Y / 4.5) ** 2)); wear += .3 * np.exp(-(((np.abs(X) - 41.5) / .8) ** 2 + (Y / .8) ** 2))
    wear *= .7 + 1.4 * noise(h, w, 90, 60, 9); wear = wear.clip(0, .6)[..., None]
    a = a * (1 - wear) + np.array((104, 96, 58), np.float32) * wear
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8)); S = 2
    m = Image.new("L", (w * S, h * S), 0); d = ImageDraw.Draw(m)
    P = lambda px, py: ((px + mx / 2) * k * S, (py + my / 2) * k * S); lw = round(.12 * k * S)
    ln = lambda *p: d.line([P(*q) for q in p], fill=235, width=lw, joint="curve")
    ln((-52.5, -34), (52.5, -34), (52.5, 34), (-52.5, 34), (-52.5, -34)); ln((0, -34), (0, 34))
    def arc(cx, cy, r, s=0, e=360):
        d.arc([*P(cx - r, cy - r), *P(cx + r, cy + r)], s, e, fill=235, width=lw)
    dot = lambda cx, cy, r: d.ellipse([*P(cx - r, cy - r), *P(cx + r, cy + r)], fill=235)
    arc(0, 0, 9.15); dot(0, 0, .15); t = math.degrees(math.acos(5.5 / 9.15))
    for s in (-1, 1):
        g = 52.5 * s
        ln((g, -20.16), (g - 16.5 * s, -20.16), (g - 16.5 * s, 20.16), (g, 20.16)); ln((g, -9.16), (g - 5.5 * s, -9.16), (g - 5.5 * s, 9.16), (g, 9.16))
        dot(g - 11 * s, 0, .13); arc(g - 11 * s, 0, 9.15, *((180 - t, 180 + t) if s > 0 else (-t, t)))
        for q in (-1, 1):
            a0 = {(1, -1): 90, (1, 1): 180, (-1, -1): 0, (-1, 1): 270}[(s, q)]; arc(g, 34 * q, 1, a0, a0 + 90)
    m = m.resize((w, h), Image.LANCZOS)
    m = Image.fromarray((np.asarray(m) * (.86 + .3 * noise(h, w, 400, 260, 5)).clip(.6, 1)).clip(0, 255).astype(np.uint8))
    im.paste((226, 230, 220), (0, 0), m); im.save(OUT / "pitch_color.jpg", quality=90)
    # briznas: trazos orientados al azar, envolventes en ambos ejes
    n = 1024; hm = Image.new("L", (n, n), 60); d = ImageDraw.Draw(hm)
    for i in range(15000):
        x0, y0 = rng.random(2) * n; an = rng.normal(0, .8) + (math.pi if rng.random() < .5 else 0); le = rng.uniform(14, 44); c = int(70 + 180 * i / 15000 * rng.uniform(.6, 1))
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                if -60 < x0 + ox < n + 60 and -60 < y0 + oy < n + 60:
                    d.line([(x0 + ox, y0 + oy), (x0 + ox + le * math.sin(an), y0 + oy + le * math.cos(an))], fill=c, width=int(rng.integers(2, 5)))
    H = np.asarray(hm).astype(np.float32) / 255
    det = np.dstack([H * .95 + .22, H * 1.0 + .24, H * .72 + .2]); Image.fromarray((det * 200).clip(0, 255).astype(np.uint8)).save(OUT / "grass_detail.jpg", quality=88)
    gx, gy = np.roll(H, -1, 1) - np.roll(H, 1, 1), np.roll(H, -1, 0) - np.roll(H, 1, 0)
    N = np.dstack([-gx * 2.2, gy * 2.2, np.ones_like(H)]); N /= np.linalg.norm(N, axis=2, keepdims=True)
    Image.fromarray(((N * .5 + .5) * 255).astype(np.uint8)).save(OUT / "grass_normal.jpg", quality=90)


def crowd_texture():
    """Mosaico de 64 asientos x 8 filas con dos pasillos de escaleras; una fila de textura por escalón."""
    cw, ch = 64, 128; im = Image.new("RGB", (64 * cw, 8 * ch), (16, 18, 30)); d = ImageDraw.Draw(im)
    shirts = [(30, 44, 112), (126, 18, 44), (44, 46, 58), (22, 22, 28), (150, 150, 156), (70, 62, 54), (36, 62, 96), (168, 138, 46), (92, 30, 34)]
    skins = [(196, 150, 122), (176, 128, 100), (150, 104, 78), (92, 60, 44)]
    for r in range(8):
        for c in range(64):
            x, y = c * cw, r * ch
            if c % 32 == 0:
                d.rectangle([x, y, x + cw, y + ch], fill=(92, 92, 98)); d.rectangle([x, y + 58, x + cw, y + 70], fill=(150, 146, 120)); d.rectangle([x, y + 70, x + cw, y + ch], fill=(66, 66, 72)); continue
            bs = shirts[rng.integers(len(shirts))]; d.rectangle([x, y, x + cw, y + 70], fill=tuple(int(v * .75 + 14) for v in bs)); d.ellipse([x - 14, y - 22, x + 14, y + 10], fill=(120, 88, 70))      # la fila de detrás
            d.rectangle([x + 4, y + 66, x + 59, y + 127], fill=(34, 48, 108) if (c // 6) % 2 else (104, 28, 48))
            if rng.random() < .93:
                j = rng.integers(-5, 6); u = rng.integers(-10, 8); s = shirts[rng.integers(len(shirts))]; k = skins[rng.choice(4, p=[.45, .3, .15, .1])]
                b = rng.uniform(.8, 1.35); s = tuple(min(255, int(v * b * 1.25 + 16)) for v in s); k = tuple(min(255, int(v * b)) for v in k); hx = x + 32 + j; hy = y + 34 + u
                d.rounded_rectangle([hx - 21, hy + 19, hx + 21, y + 128], 12, fill=s)
                if s[0] < 40 and s[2] > 60 * b:
                    d.rectangle([hx - 7, hy + 20, hx + 7, y + 128], fill=tuple(int(v * b) for v in (126, 18, 44)))
                up = rng.random()
                if up < .16:
                    for q in (-1, 1): d.line([(hx + q * 18, hy + 30), (hx + q * 25, hy - 14)], fill=k, width=8)
                elif up < .3:
                    d.rectangle([hx - 26, hy + 14, hx + 26, hy + 25], fill=(170, 140, 50)); d.rectangle([hx - 9, hy + 14, hx + 9, hy + 25], fill=(130, 20, 44))
                d.ellipse([hx - 11, hy - 14, hx + 11, hy + 15], fill=k); d.pieslice([hx - 12, hy - 17, hx + 12, hy + 9], 180, 360, fill=tuple(int(v * rng.uniform(.4, 1.4)) for v in (42, 32, 26)))
    im = im.filter(ImageFilter.GaussianBlur(1.1)); im.save(OUT / "crowd.jpg", quality=86); return OUT / "crowd.jpg"


def boards_texture():
    """Publicidad estática neutra: sin marcas registradas."""
    im = Image.new("RGB", (4096, 128), (18, 30, 80)); d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT, 82)
    items = [("COPA DEL REY 2006-07", (178, 20, 40), (255, 255, 255)), ("BARCELONA", (18, 34, 100), (244, 196, 60)), ("SEMIFINAL", (240, 240, 240), (20, 30, 70)), ("MÉS QUE UN CLUB", (244, 190, 40), (20, 34, 96)),
             ("CAMP NOU", (18, 34, 100), (255, 255, 255)), ("18 · 04 · 2007", (24, 24, 28), (244, 196, 60)), ("GETAFE", (30, 70, 160), (255, 255, 255)), ("FAIR PLAY", (28, 110, 60), (255, 255, 255))]
    for i, (t, bg, fg) in enumerate(items):
        d.rectangle([i * 512, 0, i * 512 + 511, 128], fill=bg); fs = f
        while d.textlength(t, fs) > 470: fs = ImageFont.truetype(FONT, fs.size - 4)
        d.text((i * 512 + 256, 64), t, font=fs, fill=fg, anchor="mm")
    im.save(OUT / "boards.jpg", quality=90); return OUT / "boards.jpg"


def ring(rx, ry, n=96, p=3.2):
    """Superelipse: el contorno redondeado del Camp Nou."""
    t = np.linspace(0, 2 * math.pi, n + 1); c, s = np.cos(t), np.sin(t)
    q = np.column_stack([np.sign(c) * np.abs(c) ** (2 / p) * rx, np.sign(s) * np.abs(s) ** (2 / p) * ry])
    return q, np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])


def obj(name, V, F, UV, mat):
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); ul = me.uv_layers.new()
    ul.data.foreach_set("uv", np.array([UV[i] for f in F for i in f], np.float32).ravel()); me.materials.append(mat); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); return o


TIERS = [(22, 1.4, 0, .42, .84, 24), (21, 12.8, 15.5, .52, .80, 28), (24, 26.6, 28.0, .66, .78, 32)]   # filas, altura, retranqueo, contrahuella, huella, tramos entre pasillos


def at_ring(off, u):
    """Punto y tangente del anillo a la fracción de perímetro u."""
    q, s = ring(L / 2 + 10.5 + off, W / 2 + 9 + off, 384); a = (u % 1) * s[-1]; i = min(int(np.searchsorted(s, a, "right")) - 1, len(s) - 2); t = q[i + 1] - q[i]; le = np.linalg.norm(t)
    return q[i] + t * (a - s[i]) / le, t / le


def signs_texture():
    """Atlas emisivo: palcos con luz (arriba), faja con textos (centro) y videomarcador (abajo)."""
    im = Image.new("RGB", (2048, 1024), (10, 12, 22)); d = ImageDraw.Draw(im)
    for i in range(32):
        x = i * 64; w = rng.uniform(.45, 1.0); d.rectangle([x + 4, 16, x + 59, 236], fill=tuple(int(v * w) for v in (214, 176, 116))); d.rectangle([x + 4, 176, x + 59, 236], fill=(44, 34, 34)); d.line([(x + 32, 16), (x + 32, 236)], fill=(30, 28, 34), width=3)
        for q in range(rng.integers(1, 4)):
            hx = x + rng.integers(12, 52); d.ellipse([hx - 6, 104, hx + 6, 118], fill=(58, 40, 34)); d.rounded_rectangle([hx - 10, 118, hx + 10, 180], 5, fill=(30, 28, 40))
    d.rectangle([0, 256, 2048, 383], fill=(22, 36, 104))
    for i, (t, c) in enumerate([("MÉS QUE UN CLUB", (244, 196, 60)), ("CAMP NOU", (255, 255, 255)), ("BARCELONA", (244, 196, 60)), ("FORÇA BARÇA", (255, 255, 255))]):
        if i % 2: d.rectangle([i * 512, 256, i * 512 + 511, 383], fill=(130, 18, 44))
        ft = ImageFont.truetype(FONT, 90)
        while d.textlength(t, ft) > 450: ft = ImageFont.truetype(FONT, ft.size - 4)
        d.text((i * 512 + 256, 320), t, font=ft, fill=c, anchor="mm")
    d.rectangle([0, 400, 1023, 1023], fill=(6, 8, 12)); d.rectangle([14, 414, 1009, 1009], outline=(70, 74, 84), width=8); A = (255, 188, 60); F = lambda z: ImageFont.truetype(FONT, z)
    d.text((512, 490), "COPA DEL REY", font=F(84), fill=A, anchor="mm")
    for y, n, g in ((640, "BARCELONA", "1"), (780, "GETAFE", "0")): d.text((70, y), n, font=F(108), fill=(240, 240, 240), anchor="lm"); d.text((930, y), g, font=F(128), fill=A, anchor="mm")
    d.text((512, 920), "28'", font=F(110), fill=A, anchor="mm"); im.save(OUT / "signs.jpg", quality=90); return OUT / "signs.jpg"


def box(name, c, half, mat, t=(1, 0)):
    """Caja orientada: half = (a lo largo de t, en profundidad, en altura)."""
    t = np.array([*t, 0.]); n = np.array([-t[1], t[0], 0]); c = np.array(c, float); V = [tuple(c + t * a * half[0] + n * b * half[1] + np.array([0, 0, e * half[2]])) for a in (-1, 1) for b in (-1, 1) for e in (-1, 1)]
    return obj(name, V, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3), (0, 2, 6, 4)], [(0, 0)] * 8, mat)


def band(name, off, z0, z1, n_tex, v0, v1, mat, u0=0., u1=1.):
    """Faja vertical continua alrededor del anillo con textura repetida."""
    V, F, U = [], [], []; n = n_tex * 8
    for i in range(n):
        a, b = at_ring(off, i / n)[0], at_ring(off, (i + 1) / n)[0]; k = len(V); x1 = u0 + (u1 - u0) * (1 - (i % 8) / 8); x0 = x1 - (u1 - u0) / 8
        V += [(*a, z0), (*b, z0), (*b, z1), (*a, z1)]; U += [(x1, v0), (x0, v0), (x0, v1), (x1, v1)]; F.append((k + 1, k, k + 3, k + 2))
    obj(name, V, F, U, mat)


def bowl():
    crowd = bc.material("crowd", crowd_texture(), rough=1, spec=0); conc = bc.material("concrete", color=(.035, .045, .10), rough=.95, spec=.1); step = bc.material("stand_steps", color=(.045, .05, .075), rough=.95, spec=.1)
    seatb = bc.material("seats_blue", color=(.02, .04, .22), rough=.6); seatr = bc.material("seats_red", color=(.22, .012, .04), rough=.6); stair = bc.material("stairs", color=(.30, .30, .31), rough=.9); dark = bc.material("vomitory", color=(.004, .004, .006), rough=1); rail = bc.material("rail", color=(.55, .56, .6), rough=.4)
    signs = bc.material("signs_emissive", signs_texture(), rough=.6)
    V, F, UV, CV, CF, CU, SV, SF, seats, chairs = [], [], [], [], [], [], [], [], [], {0: ([], []), 1: ([], [])}
    for ti, (rows, h0, r0, rise, run, blocks) in enumerate(TIERS):
        for r in range(rows):
            off = r0 + r * run; q, s = ring(L / 2 + 10.5 + off, W / 2 + 9 + off, 192); z = h0 + r * rise; n = len(q)
            if ti == 0:                                          # grada baja: escalones y butacas reales; el público 3D se instancia desde crowd_seats.json
                back = ring(L / 2 + 10.5 + off + run, W / 2 + 9 + off + run, 192)[0]; b = len(SV)
                for i in range(n): SV += [(*q[i], z - rise), (*q[i], z), (*back[i], z)]
                for i in range(n - 1): SF += [(b + 3 * i + 3, b + 3 * i, b + 3 * i + 1, b + 3 * i + 4), (b + 3 * i + 4, b + 3 * i + 1, b + 3 * i + 2, b + 3 * i + 5)]
                per = round(s[-1] / blocks / .56)
                qq, ss = ring(L / 2 + 10.5 + off + .45, W / 2 + 9 + off + .45, 384)
                for bl in range(blocks):
                    for c in range(1, per - 1):
                        u = (bl + (c + .5) / per) / blocks; a = u * ss[-1]; i = min(int(np.searchsorted(ss, a, "right")) - 1, len(ss) - 2); t = qq[i + 1] - qq[i]; t = t / np.linalg.norm(t); p = qq[i] + t * (a - ss[i]); m = np.array([-t[1], t[0]]); m = m if m @ p < 0 else -m
                        CVv, CFf = chairs[(bl // 2) % 2]; k = len(CVv); e = p - m * .12
                        for w, hh in ((-.23, .25), (.23, .25), (.23, .72), (-.23, .72)): CVv.append((*(e + t * w - m * (.1 if hh > .5 else 0)), z + hh))
                        CFf.append((k, k + 1, k + 2, k + 3))
                        if rng.random() < .95: seats.append([round(p[0] * 100), round(z * 100), round(-p[1] * 100), round(math.atan2(m[0], -m[1]) * 1000)])
                continue
            b = len(V); back = ring(L / 2 + 10.5 + off + .30, W / 2 + 9 + off + .30, 192)[0]
            for i in range(n):
                V += [(*q[i], z), (*back[i], z + .92)]; v = (r % 8) / 8; u = s[i] / s[-1] * blocks / 2; UV += [(u, 1 - v - .125), (u, 1 - v)]
            F += [(b + 2 * i + 2, b + 2 * i, b + 2 * i + 1, b + 2 * i + 3) for i in range(n - 1)]
        for off, z0, z1 in ((r0 - .4, h0 - (1.4 if ti == 0 else 2.6), h0 + .35), (r0 + rows * run + .3, h0 + rows * rise - .5, h0 + rows * rise + 1.6)):
            q, s = ring(L / 2 + 10.5 + off, W / 2 + 9 + off, 192); b = len(CV); n = len(q)
            for i in range(n): CV += [(*q[i], z0), (*q[i], z1)]; CU += [(0, 0)] * 2
            CF += [(b + 2 * i + 2, b + 2 * i, b + 2 * i + 1, b + 2 * i + 3) for i in range(n - 1)]
        for bl in range(blocks):                                  # escaleras (grada baja), vomitorios y barandillas
            u = bl / blocks
            if ti == 0:
                for r in range(rows): p, t = at_ring(r0 + r * run + .42, u); box("stairs", (*p, h0 + r * rise + .02), (.52, .42, .04), stair, t)
            if bl % 2 == 0:
                rr = 9; off = r0 + rr * run; p, t = at_ring(off, u + .5 / blocks / 6); z = h0 + rr * rise; box("vomitory", (*p, z + 1.05), (1.5, .55, 1.15), dark, t); box("vomitory_frame", (*p, z + 2.3), (1.75, .65, .12), conc, t)
                for q_ in (-1, 1): box("vomitory_frame", (*(p + t * q_ * 1.62), z + 1.05), (.12, .65, 1.25), conc, t)
        for i in range(blocks * 8):
            p, t = at_ring(r0 - .35, i / (blocks * 8)); box("rail", (*p, h0 + .75), (.025, .025, .42), rail, t)
        q, s = ring(L / 2 + 10.5 + r0 - .35, W / 2 + 9 + r0 - .35, 192); b = len(CV)
    obj("crowd", V, F, UV, crowd); obj("concrete", CV, CF, CU, conc); obj("steps", SV, SF, [(0, 0)] * len(SV), step)
    for k, m in ((0, seatb), (1, seatr)): obj("seats", chairs[k][0], chairs[k][1], [(0, 0)] * len(chairs[k][0]), m)
    band("rail", -.35, 2.52, 2.58, 24, 0, 0, rail)
    band("boxes", 15.02, 10.3, 12.5, 26, .765, .99, signs); band("fascia_1", 14.95, 12.55, 13.3, 12, .627, .749, signs); band("fascia_2", 27.4, 24.7, 26.2, 10, .627, .749, signs)
    (OUT / "crowd_seats.json").write_text(json.dumps(seats, separators=(",", ":"))); print("asientos 3D", len(seats))
    # videomarcadores sobre los dos fondos, mirando al campo
    for sx in (-1, 1):
        x = sx * (L / 2 + 47); w = 9.5; box("scoreboard_frame", (x + sx * .7, 0, 50.5), (w + .5, .5, 5.9), conc, (0, 1)); y = [w, -w] if sx > 0 else [-w, w]
        obj("scoreboard", [(x, y[0], 45), (x, y[1], 45), (x, y[1], 56), (x, y[0], 56)], [(0, 1, 2, 3)], [(0, 0), (.5, 0), (.5, .609), (0, .609)], signs)
        for q_ in (-6, 6): box("scoreboard_leg", (x + sx * 1, q_, 42), (.3, .3, 4), conc)
    # estructura de la visera: cerchas y tirantes
    for x in range(-60, 61, 10):
        box("truss", (x, W / 2 + 41, 49.6), (.16, 20, .35), rail); box("truss_post", (x, W / 2 + 59, 45), (.3, .3, 6), conc)
    # torres de focos en las esquinas
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = np.array([sx * 82., sy * 66.]); box("mast", (*c, 34), (.8, .8, 34), conc)
    # visera de tribuna (lado -Z del campo, detrás de la cámara de TV)
    roof = bc.material("roof", color=(.16, .17, .2), rough=.7); y0 = W / 2 + 9
    obj("roof", [(-62, y0 + 12, 47), (62, y0 + 12, 47), (62, y0 + 52, 50), (-62, y0 + 52, 50)], [(0, 1, 2, 3)], [(0, 0)] * 4, roof)
    lamp = bc.material("floodlight_emissive", color=(1, 1, 1)); b_ = lamp.node_tree.nodes["Principled BSDF"]; b_.inputs["Emission Color"].default_value = (1, .97, .9, 1); b_.inputs["Emission Strength"].default_value = 6
    V, F = [], []
    q, s = ring(L / 2 + 10.5 + 49, W / 2 + 9 + 49, 72)
    for i in range(0, 72, 2):
        c = q[i]; t = q[(i + 1) % 72] - q[i - 1]; t /= np.linalg.norm(t)
        for j in range(4):
            for k in range(2):
                p = c + t * (j - 1.5) * 1.1; z = 47.5 + k * 1.1; b = len(V); V += [(p[0] - t[0] * .42, p[1] - t[1] * .42, z), (p[0] + t[0] * .42, p[1] + t[1] * .42, z), (p[0] + t[0] * .42, p[1] + t[1] * .42, z + .8), (p[0] - t[0] * .42, p[1] - t[1] * .42, z + .8)]; F.append((b, b + 1, b + 2, b + 3))
    obj("floodlights", V, F, [(0, 0)] * len(V), lamp)


def boards():
    m = bc.material("boards", boards_texture(), rough=.6); V, F, UV = [], [], []
    def strip(a, b, u0):
        a, b = np.array(a, float), np.array(b, float); le = np.linalg.norm(b - a); n = round(le / 32) or 1; k = len(V)
        for i in range(n):
            p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n; k = len(V); V.extend([(*p, 0), (*q, 0), (*q, 1.0), (*p, 1.0)]); UV.extend([(1, 0), (0, 0), (0, 1), (1, 1)]); F.append((k, k + 1, k + 2, k + 3))
    strip((-54, -39.5), (54, -39.5), 0)
    strip((57.5, -36), (57.5, 36), 0); strip((-57.5, 36), (-57.5, -36), 0)
    # la banda lejana se lee desde el campo
    k = len(V); obj("boards", [(x, y, z) for x, y, z in V], F, UV, m); m.use_backface_culling = False


def goal(side):
    """Portería 7.32x2.44 con red de malla real; vértices de red en 'net_±' para simular el impacto en tiempo real."""
    white = bc.material("goal_post", color=(.93, .93, .93), rough=.3); netm = bc.material("net", color=(.88, .88, .9), rough=.9)
    def tube(a, b, r, mat, name, n=12):
        a, b = np.array(a, float), np.array(b, float); d = b - a; d /= np.linalg.norm(d); u = np.cross(d, [0, 0, 1] if abs(d[2]) < .9 else [1, 0, 0]); u /= np.linalg.norm(u); w = np.cross(d, u); V = []
        for p in (a, b): V += [tuple(p + r * (u * math.cos(2 * math.pi * i / n) + w * math.sin(2 * math.pi * i / n))) for i in range(n)]
        o = obj(name, V, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], [(0, 0)] * len(V), mat); o.data.polygons.foreach_set("use_smooth", [True] * n)
    s = side; g = s * L / 2; t = "R" if s > 0 else "L"; r = .06; hw = 3.66 + r
    tube((g, -hw, 0), (g, -hw, 2.5), r, white, f"post_a_{t}"); tube((g, hw, 0), (g, hw, 2.5), r, white, f"post_b_{t}"); tube((g, -hw - r, 2.5), (g, hw + r, 2.5), r, white, f"bar_{t}")
    dtop, dbot = 1.0, 2.1
    for y in (-hw, hw): tube((g, y, 2.5), (g + s * dtop, y, 2.5), .025, white, f"stay_{t}_{y > 0}")
    # red: cada panel es una rejilla de cintas finas
    V, F = [], []
    def panel(fn, nu, nv):
        th = .005
        def line(p, q):
            p, q = np.array(p, float), np.array(q, float); d = q - p; d /= np.linalg.norm(d) + 1e-9
            for side_ in ((np.cross(d, [s, .2, .1])), ):
                w = side_ / (np.linalg.norm(side_) + 1e-9) * th; b = len(V); V.extend([tuple(p - w), tuple(q - w), tuple(q + w), tuple(p + w)]); F.append((b, b + 1, b + 2, b + 3))
        for i in range(nu + 1):
            for j in range(nv + 1):
                if i < nu: line(fn(i / nu, j / nv), fn((i + 1) / nu, j / nv))
                if j < nv: line(fn(i / nu, j / nv), fn(i / nu, (j + 1) / nv))
    prof = lambda v: g + s * (dbot + (dtop - dbot) * v ** 1.6)
    panel(lambda u, v: (prof(v) + s * .10 * math.sin(math.pi * u) * math.sin(math.pi * v), -hw + 2 * hw * u, 2.5 * v), 56, 20)
    panel(lambda u, v: (g + s * dtop * v, -hw + 2 * hw * u, 2.5 - .07 * math.sin(math.pi * v)), 56, 8)
    for y in (-hw, hw): panel(lambda u, v, y=y: (g + (prof(v) - g) * u, y, 2.5 * v), 14, 20)
    obj(f"net_{t}", V, F, [(0, 0)] * len(V), netm)


def extras():
    m = bc.material("flagpole", color=(.95, .85, .2), rough=.5); f = bc.material("cornerflag", color=(.8, .1, .15), rough=.8); b = bc.material("bench", color=(.05, .08, .25), rough=.35); d = bc.material("tunnel", color=(.02, .02, .03), rough=1)
    for x in (-L / 2, L / 2):
        for y in (-W / 2, W / 2):
            bpy.ops.mesh.primitive_cylinder_add(radius=.018, depth=1.5, vertices=8, location=(x, y, .75)); bpy.context.object.data.materials.append(m)
            k = -1 if x > 0 else 1; obj("flag", [(x, y, 1.5), (x + k * .42, y, 1.45), (x + k * .4, y + .04, 1.15), (x, y, 1.2)], [(0, 1, 2, 3)], [(0, 0)] * 4, f)
    for cx in (-14, 14):                                    # banquillos en la banda de tribuna (y>0)
        for i in range(9):
            bpy.ops.mesh.primitive_cube_add(location=(cx + (i - 4) * .7, 39.2, .45)); o = bpy.context.object; o.scale = (.27, .28, .08); o.data.materials.append(b)
            bpy.ops.mesh.primitive_cube_add(location=(cx + (i - 4) * .7, 39.5, .8)); o = bpy.context.object; o.scale = (.27, .06, .4); o.data.materials.append(b)
        obj("dugout", [(cx - 3.6, 40.0, 0), (cx + 3.6, 40.0, 0), (cx + 3.6, 40.0, 1.9), (cx - 3.6, 40.0, 1.9), (cx - 3.6, 38.5, 2.1), (cx + 3.6, 38.5, 2.1)], [(0, 1, 2, 3), (3, 2, 5, 4)], [(0, 0)] * 6, b)
    bpy.ops.mesh.primitive_cube_add(location=(0, 42.2, 1.2)); o = bpy.context.object; o.name = "tunnel"; o.scale = (2.2, .9, 1.25); o.data.materials.append(d)
    # segunda línea de vallas y cámaras de TV a pie de campo; las personas se instancian en la escena
    for x, y in ((56.2, 14), (56.2, -13), (20, -37.6), (-12, -37.6)):
        box("tv_cam", (x, y, 1.45), (.34, .14, .17), d); box("tv_cam_lens", (x - .4 if x > 50 else x, y if x > 50 else y + .4, 1.45), (.12, .1, .1), b); box("tv_cam_leg", (x, y, .65), (.05, .05, .65), d)
    g = bc.material("track", color=(.055, .10, .035), rough=1)
    o = obj("surround", [(-75, -55, -.02), (75, -55, -.02), (75, 55, -.02), (-75, 55, -.02)], [(0, 1, 2, 3)], [(0, 0)] * 4, g)


def main():
    OUT.mkdir(exist_ok=True); bpy.ops.wm.read_factory_settings(use_empty=True)
    pitch_textures(); bowl(); boards(); goal(1); goal(-1); extras()
    pm = bc.material("pitch", OUT / "pitch_color.jpg", rough=.9, spec=.15); hx, hy = 56.5, 56.5 * 2688 / 4096
    obj("pitch", [(-hx, -hy, 0), (hx, -hy, 0), (hx, hy, 0), (-hx, hy, 0)], [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], pm)
    groups = {}                                                   # una malla por material: menos llamadas de dibujo
    for o in list(bpy.data.objects):
        if o.type == "MESH" and not o.name.startswith("net_"): groups.setdefault(o.data.materials[0].name, []).append(o)
    for name, os_ in groups.items():
        if len(os_) > 1:
            with bpy.context.temp_override(active_object=os_[0], object=os_[0], selected_objects=os_, selected_editable_objects=os_): bpy.ops.object.join()
        os_[0].name = name
    out = OUT / "camp_nou_2007.glb"
    bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", export_yup=True, export_animations=False)
    print("OK estadio", out.stat().st_size)


if __name__ == "__main__":
    main()
