"""Escribe characters/**/profile.json: la única fuente de parámetros de cada jugador.
Los rasgos faciales son una aproximación manual con sliders de MakeHuman, no un escaneo."""
import json
from pathlib import Path
C = Path(__file__).resolve().parents[1] / "characters"
WH, YE, BK = [226, 229, 232], [226, 200, 40], [28, 28, 31]
CAU, CAU2, AFR, MID = ("skin_young_caucasian_male_bare.jpg", "skin_young_caucasian_male2_bare.jpg",
                       "skin_young_african_male_bare.jpg", "skin_middleage_caucasian_male_bare.jpg")
EXAG = 1.9          # los rasgos se acentúan para que se distingan a distancia de cámara
def P(id, name, no, kit, h, mus, wei, face, skin, tint, eyes, brow, hair, shirt=None, boots=(BK, WH), **kw):
    b = {"muscle": mus, "weight": wei, **kw.pop("body", {})}
    face = {k: round(max(-1, min(1, v * EXAG)), 3) for k, v in face.items()}
    d = dict(id=id, name=name, shirt_name=shirt, number=no, kit=kit, height_cm=h, body=b, face=face,
             skin=dict(texture=skin, tint=tint), eyes=eyes, brows=f"eyebrow{brow:03}", hair=hair,
             boots=dict(main=boots[0], accent=boots[1]), **kw)
    f = C / id / "profile.json"; f.parent.mkdir(parents=True, exist_ok=True)
    if f.exists(): d.update({k: v for k, v in json.loads(f.read_text()).items() if k not in d})      # conserva lo medido al construir
    f.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n")
H = lambda style, col, **k: dict(style=style, color=col, **k)
B, G, GF, GG, RF = "barca_home_0607", "barca_gk_0607", "getafe_away_0607", "getafe_gk_0607", "referee_0607"

P("messi_2007", "Lionel Messi", 19, B, 169, .40, .33,
  {"head/head-oval": .35, "head/head-age": -.25, "head/head-scale-horiz": -.15, "nose/nose-scale-horiz": .35, "nose/nose-volume": .3,
   "nose/nose-point-width": .35, "nose/nose-hump": .2, "nose/nose-scale-vert": .15, "mouth/mouth-scale-horiz": .1, "mouth/mouth-upperlip-volume": -.35,
   "mouth/mouth-lowerlip-volume": -.1, "chin/chin-width": -.25, "chin/chin-prominent": .15, "cheek/cheek-bones": .15, "cheek/cheek-volume": -.15,
   "eyes/eye-scale": -.12, "eyes/eye-trans": -.1, "forehead/forehead-scale-vert": -.1, "ears/ear-wing": .25},
  CAU, [1.0, .93, .88], "brown", 6, H("long01", [44, 29, 20], long=True, length=.50, hug=.42, brow_color=[52, 36, 26]),
  "Messi", (WH, [38, 78, 170]), lod="hero", age=19, long_sleeves=True, foot="left", armspan_note="zancada corta, centro de gravedad bajo")
P("xavi_2007", "Xavi Hernández", 6, B, 170, .52, .42,
  {"head/head-oval": .3, "nose/nose-scale-vert": .3, "nose/nose-hump": .35, "nose/nose-scale-depth": .2, "chin/chin-height": .15, "mouth/mouth-upperlip-volume": -.3,
   "eyebrows/eyebrows-trans": -.3, "cheek/cheek-volume": -.2, "ears/ear-scale": .2},
  CAU2, [1.0, .92, .85], "darkbrown", 11, H("short04", [26, 20, 17]), "Xavi")
P("etoo_2007", "Samuel Eto'o", 9, B, 180, .72, .42,
  {"head/head-oval": .3, "cheek/cheek-bones": .35, "chin/chin-prominent": .2, "forehead/forehead-scale-vert": .2, "ears/ear-scale": -.1},
  AFR, [.92, .86, .84], "darkbrown", 7, H("afro01", [22, 18, 16], tight=.4), "Eto'o", (WH, [30, 30, 34]), body={"african": 1.0})
P("deco_2007", "Deco", 20, B, 174, .55, .45,
  {"head/head-rectangular": .3, "nose/nose-scale-horiz": .3, "nose/nose-point": -.2, "mouth/mouth-scale-horiz": .2, "chin/chin-width": .2, "cheek/cheek-volume": -.15},
  CAU2, [.95, .84, .75], "darkbrown", 11, H("short01", [24, 18, 15]), "Deco")
P("iniesta_2007", "Andrés Iniesta", 24, B, 171, .48, .40,
  {"head/head-round": .3, "nose/nose-scale-vert": .25, "nose/nose-scale-depth": .2, "mouth/mouth-scale-horiz": -.15, "mouth/mouth-upperlip-volume": -.35,
   "chin/chin-prominent": -.15, "forehead/forehead-scale-vert": .25},
  CAU, [1.03, 1.0, .98], "brown", 5, H("short04", [52, 38, 29]), "A. Iniesta")
P("puyol_2007", "Carles Puyol", 5, B, 178, .75, .48,
  {"head/head-rectangular": .5, "nose/nose-scale-vert": .3, "nose/nose-hump": .4, "nose/nose-width2": .3, "chin/chin-height": .3, "chin/chin-width": .3,
   "cheek/cheek-bones": .4, "cheek/cheek-volume": -.35, "eyebrows/eyebrows-trans": -.3},
  CAU2, [1.0, .92, .85], "brown", 12, H("culturalibre_hair_05", [64, 42, 28], long=True, length=1.75, hug=0), "Puyol", captain=True)
P("zambrotta_2007", "Gianluca Zambrotta", 11, B, 181, .66, .44,
  {"head/head-square": .25, "nose/nose-scale-vert": .15, "chin/chin-width": .25, "cheek/cheek-bones": .2, "mouth/mouth-scale-horiz": .1},
  CAU2, [.98, .90, .83], "brown", 11, H("short01", [30, 23, 18]), "Zambrotta")
P("jorquera_2007", "Albert Jorquera", 25, G, 183, .60, .46, {"head/head-oval": .3, "nose/nose-scale-vert": .2, "chin/chin-height": .15},
  CAU, [1.0, .94, .9], "brown", 5, H("culturalibre_hair_02", [38, 27, 20]), "Jorquera", gloves=[236, 236, 232])
P("gudjohnsen_2007", "Eidur Gudjohnsen", 7, B, 185, .66, .50, {"head/head-square": .3, "nose/nose-scale-horiz": .15, "chin/chin-width": .2},
  CAU, [1.04, 1.0, .98], "blue", 3, H("short02", [188, 156, 104], brow_color=[150, 120, 80]), "Gudjohnsen", extra="Aparece en el vídeo de referencia")
g = "getafe_defenders_2007/"
P(g + "paredes", "Javier Paredes", 3, GF, 173, .56, .43, {"head/head-oval": .25, "nose/nose-scale-vert": .15, "cheek/cheek-volume": -.2}, CAU2, [1, .92, .85], "brown", 8, H("short01", [28, 21, 17]), "Paredes")
P(g + "nacho", "Nacho Pérez", 21, GF, 180, .58, .44, {"head/head-rectangular": .3, "nose/nose-hump": .25, "chin/chin-height": .1}, CAU, [1, .93, .87], "brown", 5, H("short02", [46, 33, 24]), "Nacho")
P(g + "alexis", "Alexis Ruano", 4, GF, 182, .66, .46, {"head/head-square": .3, "nose/nose-scale-horiz": .15, "chin/chin-width": .2}, CAU2, [.97, .88, .80], "darkbrown", 11, H("culturalibre_hair_02", [26, 20, 16]), "Alexis")
P(g + "belenguer", "David Belenguer", 2, GF, 183, .64, .47, {"head/head-oval": .3, "head/head-age": .2, "nose/nose-scale-vert": .25}, CAU, [1.02, .97, .92], "green", 3, H("short01", [150, 116, 72], brow_color=[104, 78, 52]), "Belenguer")
P(g + "cortes", "David Cortés", 14, GF, 175, .57, .44, {"head/head-triangular": .2, "nose/nose-scale-horiz": .1, "cheek/cheek-bones": .2}, CAU2, [.98, .90, .82], "brown", 8, H("short04", [30, 22, 18]), "Cortés")
P(g + "luis_garcia_gk", "Luis García", 13, GG, 185, .62, .47, {"head/head-rectangular": .3, "chin/chin-height": .2, "nose/nose-scale-vert": .15}, CAU, [1, .94, .89], "brown", 11, H("short01", [36, 26, 20]), "Luis García", gloves=[210, 214, 220])
P(g + "reference_24", "Centrocampista (24 en la referencia)", 24, GF, 178, .58, .44, {"head/head-oval": .2}, CAU2, [1, .92, .85], "brown", 5, H("short02", [28, 21, 17]), None, extra="Identidad sin confirmar")
r = "referee_2007/"
P(r + "perez_burrull", "Pérez Burrull", None, RF, 180, .50, .47, {"head/head-age": .3, "head/head-rectangular": .2}, MID, [1, .94, .9], "brown", 8, H("short04", [34, 27, 23]), body={"old": .15})
P(r + "assistant_1", "Juez de línea 1", None, RF, 177, .48, .47, {"head/head-oval": .3, "head/head-age": .25}, MID, [1, .95, .9], "brown", 5, H("culturalibre_hair_02", [40, 32, 27]), body={"old": .15})
P(r + "assistant_2", "Juez de línea 2", None, RF, 175, .50, .52, {"head/head-round": .3, "head/head-age": .25}, MID, [1, .92, .86], "darkbrown", 11, H("short01", [26, 22, 20]), body={"old": .2})
