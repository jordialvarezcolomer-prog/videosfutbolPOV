"""Texturas de equipación (PIL + numpy), deterministas.

Atlas de camiseta 2048x2048 (v hacia abajo):
  filas 0..1535    torso; u = ángulo alrededor del cuerpo: centro del pecho en 0.25, de la espalda en 0.75
  filas 1536..2047 mangas; izquierda u 0..0.5, derecha 0.5..1
Los escudos son formas genéricas: no se reproducen logotipos registrados.
"""
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, HT = 2048, 2048, 1536
FONT = "/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf"
ALT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

TEAMS = {
    "barca_home_0607": dict(a=(16, 45, 122), b=(140, 14, 46), stripes=14, trim=(240, 186, 40), text=(246, 196, 52),
                            shorts=(17, 44, 116), socks=(17, 44, 116), sock_band=(140, 14, 46), chest="unicef"),
    "getafe_away_0607": dict(a=(240, 214, 42), b=None, trim=(24, 30, 60), text=(20, 24, 48),
                             shorts=(240, 214, 42), socks=(240, 214, 42), sock_band=(24, 30, 60), chest=None),
    "barca_gk_0607": dict(a=(206, 214, 60), b=None, trim=(30, 30, 34), text=(24, 24, 28),
                          shorts=(30, 32, 36), socks=(206, 214, 60), sock_band=(30, 30, 34), chest="unicef"),
    "getafe_gk_0607": dict(a=(232, 234, 238), b=None, trim=(30, 34, 46), text=(24, 26, 34),
                           shorts=(28, 32, 44), socks=(232, 234, 238), sock_band=(30, 34, 46), chest=None),
    "referee_0607": dict(a=(24, 24, 27), b=None, trim=(222, 200, 60), text=(230, 230, 230),
                         shorts=(20, 20, 23), socks=(20, 20, 23), sock_band=(230, 230, 230), chest=None),
}


@lru_cache(None)
def noise(h, w, fx, fy, seed):
    r = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    for o in range(4):
        k = 2 ** o
        g = r.random((max(2, fy * k), max(2, fx * k)), np.float32)
        g[:, -1] = g[:, 0]
        im = Image.fromarray(g).resize((w, h), Image.BICUBIC)
        out += (np.asarray(im) - .5) / k
    return out


def _center(d, xy, txt, font, fill, stroke=0, sf=None):
    d.text(xy, txt, font=font, fill=fill, anchor="mm", stroke_width=stroke, stroke_fill=sf)


def sleeves(team):
    """Manga larga: las mismas franjas a lo largo del brazo que la manga de la camiseta y puño vivo."""
    t = TEAMS[team]; im = Image.new("RGB", (1024, 512), t["a"]); d = ImageDraw.Draw(im)
    for i in range(4 if t["b"] else 0): d.rectangle([(2 * i + .5) * 128, 0, (2 * i + 1.5) * 128, 512], fill=t["b"])
    d.rectangle([0, 0, 1024, 26], fill=t["trim"]); return im


def jersey(team, number=None, name=None, flip=False, hem=True):
    t = TEAMS[team]
    im = Image.new("RGB", (W, H), t["a"])
    d = ImageDraw.Draw(im)
    if t["b"]:
        n = t["stripes"]; sw = W / (2 * n)
        for i in range(-1, n + 1):                       # franja azul centrada en el pecho y en la espalda
            x = W * .25 + (2 * i + 1) * sw - sw / 2 - W * .25
            d.rectangle([x, 0, x + sw, HT], fill=t["b"])
        for s in (0, 1):                                 # mangas: franjas a lo largo del brazo
            for i in range(4):
                x = s * W / 2 + (2 * i + .5) * W / 16
                d.rectangle([x, HT, x + W / 16, H], fill=t["b"])
    if hem: d.rectangle([0, H - 46, W, H], fill=t["trim"])
    for cx in (0, W / 2):                                # ribete lateral
        for x in (cx, cx + W if cx == 0 else cx):
            d.rectangle([x - 9, 560, x + 9, HT], fill=t["trim"])
    big = ImageFont.truetype(FONT, 430); mid = ImageFont.truetype(FONT, 118); small = ImageFont.truetype(FONT, 100)
    if t["chest"]:
        _center(d, (W * .25, 640), t["chest"], ImageFont.truetype(FONT, 132), t["text"])
    # escudo genérico (pecho izquierdo del jugador) y marca técnica neutra
    x, y = W * .25 + 135, 400
    d.polygon([(x - 46, y - 52), (x + 46, y - 52), (x + 46, y + 14), (x, y + 62), (x - 46, y + 14)],
              fill=t["trim"], outline=(250, 250, 250))
    d.polygon([(x - 34, y - 40), (x, y - 40), (x, y + 44), (x - 34, y + 8)], fill=t["b"] or t["a"])
    d.line([(W * .25 - 170, y), (W * .25 - 150, y + 14), (W * .25 - 100, y - 18)], fill=t["trim"], width=11)
    if number is not None:
        sf = (20, 20, 30) if t["b"] else None
        _center(d, (W * .75, 790), str(number), big, t["text"], 5 if sf else 0, sf)
        if name:
            _center(d, (W * .75, 470), name.upper(), mid, t["text"], 3 if sf else 0, sf)
    a = np.asarray(im).astype(np.float32)
    a *= (1 + .10 * noise(H, W, 10, 6, 3))[..., None]     # suciedad y variación suave
    yy = np.arange(H)[:, None]
    a *= 1 + .03 * ((yy // 3) % 2)[..., None]             # trama horizontal del tejido
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def cloth_normal(size=1024, seed=7, strength=5.0):
    """Mapa de normales de arrugas; el mismo para camisetas y pantalones."""
    n1 = noise(size, size, 7, 3, seed)
    n2 = noise(size, size, 3, 9, seed + 1)
    ridge = 1 - np.abs(n1 * 2.2 + n2 * .6)
    h = ridge.clip(0, 1) ** 2 * .5 + n2 * .35
    for _ in range(4):
        for ax in (0, 1):
            h = (np.roll(h, 1, ax) + 2 * h + np.roll(h, -1, ax)) / 4
    gy, gx = np.gradient(h)
    k = strength * size / 512
    n = np.dstack([-gx * k * 4, gy * k * 4, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return Image.fromarray(((n * .5 + .5) * 255).astype(np.uint8))


def shorts(team, number=None):
    t = TEAMS[team]
    im = Image.new("RGB", (1024, 1024), t["shorts"]); d = ImageDraw.Draw(im)
    d.rectangle([0, 984, 1024, 1024], fill=t["trim"])
    for x in (0, 512, 1024):
        d.rectangle([x - 8, 0, x + 8, 1024], fill=t["trim"])
    if number is not None:
        _center(d, (256 - 92, 700), str(number), ImageFont.truetype(FONT, 120), t["text"])
    a = np.asarray(im).astype(np.float32) * (1 + .12 * noise(1024, 1024, 8, 5, 5))[..., None]
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def socks(team):
    t = TEAMS[team]
    im = Image.new("RGB", (512, 512), t["socks"]); d = ImageDraw.Draw(im)
    d.rectangle([0, 14, 512, 62], fill=t["sock_band"]); d.rectangle([0, 84, 512, 98], fill=t["trim"])
    a = np.asarray(im).astype(np.float32)
    a *= 1 + .10 * ((np.arange(512) // 4) % 2)[None, :, None]
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def boots(main, accent):
    """u: talón 0 → puntera 1; v: contorno, 0/1 = suela, 0.5 = empeine."""
    im = Image.new("RGB", (512, 512), main); d = ImageDraw.Draw(im)
    for i in range(3):                                   # tres bandas a cada lado
        for v0, v1 in ((130, 215), (297, 382)):
            x = 205 + i * 34
            dx = 26
            pts = [(x, v0), (x + 15, v0), (x + 15 + dx, v1), (x + dx, v1)] if v0 < 256 else \
                  [(x + dx, v0), (x + dx + 15, v0), (x + 15, v1), (x, v1)]
            d.polygon(pts, fill=accent)
    d.rectangle([215, 240, 390, 272], fill=tuple(int(c * .55) for c in main))
    for i in range(6):
        d.line([(225 + i * 27, 226), (239 + i * 27, 286)], fill=(238, 238, 238), width=6)
    d.rectangle([0, 0, 512, 44], fill=accent); d.rectangle([0, 468, 512, 512], fill=accent)
    return im.filter(ImageFilter.GaussianBlur(.6))
