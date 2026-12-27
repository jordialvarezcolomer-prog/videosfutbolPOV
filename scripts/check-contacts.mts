/**
 * Mide contactos en la jugada sin renderizar: separación entre el cuerpo de Messi y el de cada rival, entre rivales,
 * y distancia pie-balón en cada toque.   npm run check:contacts
 */
import { readFileSync } from "node:fs";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { ACTORS, TOUCHES } from "../src/data/goal";
import { Actor, buildClips } from "../src/engine/Actor";
import { ballAt, TRACKS } from "../src/engine/choreography";

const L = "asset-library/", buf = readFileSync(L + "animations/football_core.glb");
const PARENT = (b: string): string | null => { const s = b.slice(-2); const m: Record<string, string> = { spine04: "root", spine02: "spine04", spine01: "spine02", neck01: "spine01", head: "neck01", jaw: "head" };
  if (b === "root") return null; if (m[b]) return m[b]; const c = b.slice(0, -2); const n: Record<string, string> = { eye: "head", clavicle: "spine01", upperarm01: "clavicle", lowerarm01: "upperarm01", lowerarm02: "lowerarm01", wrist: "lowerarm02", finger1_1: "wrist", finger1_2: "finger1_1", finger2_1: "wrist", finger2_2: "finger2_1", upperleg01: "root", lowerleg01: "upperleg01", foot: "lowerleg01", toe2_1: "foot" };
  return n[c] === "head" || n[c] === "spine01" || n[c] === "root" ? n[c] : n[c] ? n[c] + s : null; };
function skeleton(model: string) {
  const j = JSON.parse(readFileSync(`${L}characters/${model}/profile.json`, "utf8")).generated.rest_joints_m as Record<string, number[]>; const B: Record<string, THREE.Bone> = {}, g = new THREE.Group();
  for (const k of Object.keys(j)) if (!k.startsWith("hair")) { B[k] = new THREE.Bone(); B[k].name = k; }
  for (const k of Object.keys(B)) { const p = PARENT(k); const a = j[k], o = p ? j[p] : [0, 0, 0]; const d = [a[0] - o[0], a[1] - o[1], a[2] - o[2]]; if (p) B[k].position.set(d[0], -d[2], d[1]); else B[k].position.set(d[0], d[1], d[2]);   // hijos en ejes de Blender, como en el GLB
    (p ? B[p] : g).add(B[k]); }
  return g;
}
const SEG: [string, string, number][] = [];
for (const s of ["_L", "_R"]) SEG.push(["upperleg01" + s, "lowerleg01" + s, .085], ["lowerleg01" + s, "foot" + s, .055], ["foot" + s, "toe2_1" + s, .045], ["upperarm01" + s, "lowerarm01" + s, .05], ["lowerarm01" + s, "wrist" + s, .04]);
SEG.push(["root", "spine01", .14], ["neck01", "head", .1]);
function segDist(a: THREE.Vector3, b: THREE.Vector3, c: THREE.Vector3, d: THREE.Vector3) { let m = 9; for (let i = 0; i <= 6; i++) { const p = a.clone().lerp(b, i / 6), e = d.clone().sub(c), t = Math.max(0, Math.min(1, p.clone().sub(c).dot(e) / e.lengthSq())); m = Math.min(m, p.distanceTo(c.clone().addScaledVector(e, t))); } return m; }

const gltf = await new Promise<{ animations: THREE.AnimationClip[]; scene: THREE.Group }>((ok, no) => new GLTFLoader().parse(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength) as ArrayBuffer, "", ok as never, no));
const mb = readFileSync(L + "animations/messi_getafe_motion.bin"), mo = new Int16Array(mb.buffer.slice(mb.byteOffset, mb.byteOffset + mb.byteLength)); const clips = buildClips(gltf); const A = Object.fromEntries(Object.keys(ACTORS).map((k) => [k, new Actor(k, { scene: skeleton(ACTORS[k].model), animations: [] }, clips, TRACKS[k], mo)]));
const ids = Object.keys(A), worst: Record<string, { d: number; t: number; seg: string; bad: number }> = {}; const dt = 1 / 30;
const hit: Record<string, { d: number; t: number }> = {};
let sink = { y: 1, k: "", t: 0 };
for (let t = 0; t < 18; t += dt) {
  for (const k of ids) { A[k].update(t); A[k].group.updateMatrixWorld(true); }
  const P = Object.fromEntries(ids.map((k) => [k, SEG.map(([a, b]) => [a, b].map((n) => new THREE.Vector3().setFromMatrixPosition(A[k].bones.get(n)!.matrixWorld)))]));
  for (const k of ids) for (const s of ["_L", "_R"]) { const y = new THREE.Vector3().setFromMatrixPosition(A[k].bones.get("toe2_1" + s)!.matrixWorld).y; if (y < sink.y) sink = { y, k, t }; }
  const bp = new THREE.Vector3(...ballAt(t));
  for (const k of ids) if (k !== "messi") P[k].forEach(([a, b], x) => { const d = segDist(a, b, bp, bp.clone().setY(bp.y + .001)) - SEG[x][2] - .11; if (d < (hit[k]?.d ?? .3)) hit[k] = { d, t }; });
  for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++) {
    if (A[ids[i]].group.position.distanceTo(A[ids[j]].group.position) > 3) continue; let m = 9, sg = "";
    SEG.forEach((s, x) => SEG.forEach((r, y) => { const d = segDist(P[ids[i]][x][0], P[ids[i]][x][1], P[ids[j]][y][0], P[ids[j]][y][1]) - s[2] - r[2]; if (d < m) { m = d; sg = `${s[0]}~${r[0]}`; } }));
    const k = `${ids[i]}-${ids[j]}`, w = (worst[k] ??= { d: 9, t: 0, seg: "", bad: 0 }); if (m < 0) w.bad += dt; if (m < w.d) Object.assign(w, { d: m, t, seg: sg });
  }
}
console.log("Separación mínima (m; negativo = se atraviesan) y segundos atravesados");
for (const [k, w] of Object.entries(worst).sort((a, b) => a[1].d - b[1].d)) if (w.d < .25) console.log(k.padEnd(26), w.d.toFixed(2).padStart(6), `t=${w.t.toFixed(2)}`, `${w.bad.toFixed(2)}s`, w.seg);
console.log("Balón-rival (m, <0 = lo atraviesa):", Object.entries(hit).map(([k, h]) => `${k} ${h.d.toFixed(2)} t=${h.t.toFixed(2)}`).join("  ") || "ninguno a menos de 0,3");
console.log(`Bota más baja: ${sink.y.toFixed(3)} m (${sink.k}, t=${sink.t.toFixed(2)})`);
console.log("Pie-balón en cada toque (m, centro del balón a la bota)");
console.log(TOUCHES.map((q) => { const t = typeof q === "number" ? q : (q as { t: number }).t, side = typeof q === "number" ? "L" : (q as { foot: string }).foot; A.messi.update(t); A.messi.group.updateMatrixWorld(true); const b = new THREE.Vector3(...ballAt(t)); const f = (n: string) => new THREE.Vector3().setFromMatrixPosition(A.messi.bones.get(n + side)!.matrixWorld); return `${t}:${segDist(f("foot_"), f("toe2_1_"), b, b.clone().setY(b.y + .001)).toFixed(2)}`; }).join("  "));
const bad = Object.values(worst).filter((w) => w.bad > .05).length; if (process.argv.includes("--strict") && bad) { console.error(`${bad} pares se atraviesan`); process.exit(1); }
