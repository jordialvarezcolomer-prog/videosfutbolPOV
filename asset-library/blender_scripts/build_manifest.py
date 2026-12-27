"""Regenera library_manifest.json leyendo lo que hay en disco."""
import json
from pathlib import Path
L = Path(__file__).resolve().parents[1]; J = lambda p: json.loads(p.read_text())
chars = []
for f in sorted((L / "characters").rglob("profile.json")):
    p = J(f); g = p["generated"]
    chars.append(dict(id=p["id"], name=p["name"], number=p["number"], kit=p["kit"], height_cm=p["height_cm"], glb=str((f.parent / g["glb"]).relative_to(L)), profile=str(f.relative_to(L)),
                      triangles=g["triangles"], joints=g["joints"], morph_targets=g["morph_targets"], hair_bones=g["hair_bones"], animations="animations/football_core.glb", note=p.get("extra")))
clips = J(L / "animations/clips.json")
m = dict(version=1, units="metros", up="+Y", forward="+Z", skeleton="todos los huesos en orientación identidad: cualquier clip sirve para cualquier personaje",
         characters=chars, animations=dict(glb="animations/football_core.glb", fps=clips["fps"], clips=clips["clips"]),
         stadiums=[dict(id="camp_nou_2007", glb="stadiums/camp_nou_2007.glb", pitch_m=[105, 68], crowd_seats="stadiums/crowd_seats.json", net_meshes=["net_L", "net_R"])],
         props=[dict(id=f.stem, glb=str(f.relative_to(L))) for f in sorted((L / "props").glob("*.glb"))],
         audio=[str(f.relative_to(L)) for f in sorted((L / "audio").glob("*.wav"))], broadcast_packages=["broadcast_packages/tv_2007"])
(L / "library_manifest.json").write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n")
miss = [x["glb"] for k in ("characters", "stadiums", "props") for x in m[k] if not (L / x["glb"]).exists()]; print(len(chars), "personajes;", len(clips["clips"]), "clips; faltan:", miss)
