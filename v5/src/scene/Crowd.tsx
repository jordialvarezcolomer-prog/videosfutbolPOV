import { useMemo } from "react";
import * as THREE from "three";
import { useLoader } from "@react-three/fiber";
import { useGLTF } from "@react-three/drei";
import { staticFile } from "remotion";
import { BEATEN } from "../data/goal";
/** Entusiasme d'una persona: s'aixeca una part del públic amb cada defensa superat. */
const thrill = (t: number, r: number, q: number) => BEATEN.reduce((m, b, k) => (r > [.70, .40, .12][k] ? Math.max(m, smoothstep(b - .15 + q * .6, b + .2 + q * .6, t)) : m), 0);

/** Persona de pocos polígonos. aPart: 0 camiseta, 1 piel, 2 pelo, 3 pantalón. aArm: 1 = brazo (sube al celebrar). */
function person() {
  const pos: number[] = [], nor: number[] = [], part: number[] = [], arm: number[] = [];
  const push = (g: THREE.BufferGeometry, p: number, a: number, x: number, y: number, z: number) => {
    const n = g.index ? g.toNonIndexed() : g; const P = n.attributes.position, N = n.attributes.normal;
    for (let i = 0; i < P.count; i++) { pos.push(P.getX(i) + x, P.getY(i) + y, P.getZ(i) + z); nor.push(N.getX(i), N.getY(i), N.getZ(i)); part.push(p); arm.push(a); }
  };
  push(new THREE.CylinderGeometry(.205, .16, .52, 6, 1), 0, 0, 0, .84, 0); push(new THREE.CylinderGeometry(.07, .205, .09, 6, 1), 0, 0, 0, 1.145, 0);
  push(new THREE.SphereGeometry(.108, 7, 5), 1, 0, 0, 1.29, .012); push(new THREE.SphereGeometry(.118, 7, 3, 0, Math.PI * 2, 0, 1.35), 2, 0, 0, 1.305, -.014);
  push(new THREE.BoxGeometry(.32, .6, .2), 3, 0, 0, .3, 0);
  for (const s of [-1, 1]) { push(new THREE.BoxGeometry(.085, .5, .09), 0, 1, s * .235, .84, .02); push(new THREE.BoxGeometry(.075, .13, .08), 1, 1, s * .235, .53, .02); }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("normal", new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute("aPart", new THREE.Float32BufferAttribute(part, 1)); g.setAttribute("aArm", new THREE.Float32BufferAttribute(arm, 1)); return g;
}
const SHIRTS = ["#1d2c60", "#5e1a2c", "#6a1830", "#22336e", "#1b1d25", "#26282d", "#7d7d80", "#443c35", "#2c4356", "#8a7434", "#4a2229", "#2f362c", "#15171d", "#3b3e47"], SKIN = ["#c79678", "#b07f63", "#d3a88c", "#7a5138"], HAIR = ["#1b1410", "#2c2018", "#4a3524", "#0e0c0c", "#6f6a66"];
const smoothstep = (a: number, b: number, v: number) => { const t = Math.max(0, Math.min(1, (v - a) / (b - a))); return t * t * (3 - 2 * t); };
const rnd = (i: number, k: number) => { const s = Math.sin(i * 12.9898 + k * 78.233) * 43758.5453; return s - Math.floor(s); };
/** Gente a pie de campo: [x, z, yaw, color, sentado]. */
const PITCHSIDE: [number, number, number, string, number][] = [
  ...Array.from({ length: 13 }, (_, i): [number, number, number, string, number] => [56.6 + (i % 2) * .3, (i < 6 ? -14.5 : -2) + i * 1.75 + (i < 6 ? 0 : 0), -Math.PI / 2, i % 3 ? "#3b3f46" : "#c56a16", .55]),   // fotógrafos tras la portería
  ...Array.from({ length: 11 }, (_, i): [number, number, number, string, number] => [-44 + i * 9.4, 41.2, 0, "#d6e021", 0]),        // seguridad en la banda lejana
  ...Array.from({ length: 6 }, (_, i): [number, number, number, string, number] => [59.6, -30 + i * 12, Math.PI / 2, "#d6e021", 0]),
  [12, 37.2, Math.PI, "#1f3a9a", .3], [33, 37.2, Math.PI, "#1f3a9a", .3], [-14, 37.2, Math.PI, "#1f3a9a", .3], [56.4, 24, -Math.PI / 2, "#1f3a9a", .3],      // recogepelotas
  [20.5, 38.1, Math.PI, "#33363c", 0], [-11.5, 38.1, Math.PI, "#33363c", 0], [56.9, 14, -Math.PI / 2, "#33363c", 0], [56.9, -13, -Math.PI / 2, "#33363c", 0],  // operadores de cámara
];

const POSES = ["sit", "sit_lean", "stand", "clap", "cheer", "fist"] as const, NEAR = 820;
/** Material de la gente cercana: ropa, piel, pelo y pantalón por vértice; rayas blaugranas y bufanda por persona. */
function nearMaterial() {
  const m = new THREE.MeshStandardMaterial({ color: "#ffffff", roughness: .9 });
  m.onBeforeCompile = (s) => {
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nattribute float aPart;attribute vec3 aSkin,aHair,aStyle;varying float vPart;varying vec3 vSkin,vHair,vStyle,vO;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\nvPart=aPart;vSkin=aSkin;vHair=aHair;vStyle=aStyle;vO=position;");
    s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying float vPart;varying vec3 vSkin,vHair,vStyle,vO;")
      .replace("#include <color_fragment>", `#include <color_fragment>
        if(vPart>.62)diffuseColor.rgb=mix(vec3(.018,.025,.05),vec3(.05,.045,.04),vStyle.z);
        else if(vPart>.37)diffuseColor.rgb=vHair*.8;
        else if(vPart>.12)diffuseColor.rgb=vSkin;
        else{ if(vStyle.x>.5){float k=smoothstep(-.15,.15,sin(vO.x*42.));diffuseColor.rgb=mix(vec3(.008,.02,.10),vec3(.13,.006,.025),k);}
          else{float z=smoothstep(.012,.004,abs(vO.x));diffuseColor.rgb*=1.-.45*z;} } diffuseColor.rgb*=.42;`)
  };
  return m;
}

export const useCrowd = () => {
  const people = useGLTF(staticFile("props/crowd_people.glb"));
  const raw = useLoader(THREE.FileLoader, staticFile("stadiums/crowd_seats.json")) as string;
  return useMemo(() => {
    const seats = JSON.parse(raw) as number[][], n = seats.length + PITCHSIDE.length, g = person(); const inst = new Float32Array(n * 4), skin = new Float32Array(n * 3), hair = new Float32Array(n * 3);
    const uni = { uT: { value: 0 }, uJoy: { value: 0 } }, mat = new THREE.MeshLambertMaterial({ color: "#ffffff" });
    mat.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, uni);
      s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nattribute float aPart,aArm,aHide;attribute vec4 aI;attribute vec3 aSkin,aHair;varying float vPart;varying vec3 vSkin,vHair;uniform float uT,uJoy;")
        .replace("#include <begin_vertex>", `vec3 transformed=position;vPart=aPart;vSkin=aSkin;vHair=aHair;
          float joy=smoothstep(1.-aI.y,1.2-aI.y,uJoy*.75)*aI.w;float up=max(joy*step(.18,aI.y),aI.w*step(.93,aI.y)*.8);
          if(aArm>.5){float a=up*(2.5+.35*sin(uT*7.+aI.x*40.));float sd=sign(position.x);vec2 q=vec2(position.x-sd*.2,position.y-1.08);transformed.x=sd*.2+q.x*cos(a)-q.y*sin(a)*sd;transformed.y=1.08+q.x*sin(a)*sd+q.y*cos(a);}
          transformed.y-=aI.z*(1.-joy)*step(.3,position.y);
          transformed.x+=sin(uT*(2.2+2.*aI.x)+aI.y*30.)*.045*position.y;transformed.y+=joy*abs(sin(uT*(6.+aI.x*2.)+aI.y*20.))*.24;transformed*=1.-aHide;`);
      s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying float vPart;varying vec3 vSkin,vHair;")
        .replace("#include <color_fragment>", "#include <color_fragment>\nif(vPart>2.5)diffuseColor.rgb=vec3(.02,.025,.05);else if(vPart>1.5)diffuseColor.rgb=vHair;else if(vPart>.5)diffuseColor.rgb=vSkin;diffuseColor.rgb*=.42;");
    };
    const hide = new THREE.InstancedBufferAttribute(new Float32Array(n), 1); g.setAttribute("aHide", hide);
    const nm = nearMaterial(), group = new THREE.Group(), near = POSES.map((p) => {
      const src = (people.scene.getObjectByName(p) as THREE.Mesh).geometry.clone(), c = src.attributes.color; src.setAttribute("aPart", new THREE.BufferAttribute(Float32Array.from({ length: c.count }, (_, i) => c.getX(i)), 1)); src.deleteAttribute("color"); if (src.attributes.uv) src.deleteAttribute("uv");
      const at = (k: string) => { const a = new THREE.InstancedBufferAttribute(new Float32Array(NEAR * 3), 3); src.setAttribute(k, a); return a; }; const attrs = { skin: at("aSkin"), hair: at("aHair"), style: at("aStyle") };
      const m = new THREE.InstancedMesh(src, nm, NEAR); m.frustumCulled = false; m.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(NEAR * 3), 3); group.add(m); return { m, ...attrs };
    });
    const mesh = new THREE.InstancedMesh(g, mat, n); group.add(mesh); mesh.frustumCulled = false; const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), Y = new THREE.Vector3(0, 1, 0), P = new THREE.Vector3(), S = new THREE.Vector3(), C = new THREE.Color();
    for (let i = 0; i < n; i++) {
      const k = i - seats.length, f = k >= 0, p = f ? PITCHSIDE[k] : null, s = seats[i]; const h = .94 + .12 * rnd(i, 1);
      mesh.setMatrixAt(i, M.compose(p ? P.set(p[0], 0, p[1]) : P.set(s[0] / 100, s[1] / 100, s[2] / 100), Q.setFromAxisAngle(Y, p ? p[2] : s[3] / 1000 + (rnd(i, 2) - .5) * .5), S.set(h * 1.05, h * (f ? 1.2 : 1.12), h * 1.05)));
      mesh.setColorAt(i, C.set(p ? p[3] : SHIRTS[Math.floor(rnd(i, 3) * SHIRTS.length)]).multiplyScalar(p ? .7 : .45 + .5 * rnd(i, 4)));
      inst.set([rnd(i, 5), rnd(i, 6), p ? p[4] : .34 * (rnd(i, 7) < .8 ? 1 : 0), p ? 0 : 1], i * 4); C.set(SKIN[Math.floor(rnd(i, 8) ** 1.6 * 4)]).multiplyScalar(.75).toArray(skin, i * 3); C.set(HAIR[Math.floor(rnd(i, 9) * 5)]).toArray(hair, i * 3);
    }
    g.setAttribute("aI", new THREE.InstancedBufferAttribute(inst, 4)); g.setAttribute("aSkin", new THREE.InstancedBufferAttribute(skin, 3)); g.setAttribute("aHair", new THREE.InstancedBufferAttribute(hair, 3));
    /** El público salta desde que entra el balón. */
    const fr = new THREE.Frustum(), PM = new THREE.Matrix4(), p = new THREE.Vector3();
    /** Los que ocupan más de ~20 píxeles se dibujan con cuerpo humano; el resto, con el modelo ligero. */
    const update = (t: number, cam: THREE.PerspectiveCamera) => {
      uni.uT.value = t; uni.uJoy.value = BEATEN.reduce((a, b) => a + .5 * Math.max(0, Math.min(1, (t - b) / .8)), 0); fr.setFromProjectionMatrix(PM.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse));
      const k = 960 / Math.tan((cam.fov * Math.PI) / 360), pick: [number, number][] = [];
      for (let i = 0; i < n; i++) { const s = seats[i], q = i >= seats.length ? PITCHSIDE[i - seats.length] : null; if (q) p.set(q[0], .9, q[1]); else p.set(s[0] / 100, s[1] / 100 + .8, s[2] / 100); hide.array[i] = 0; if (q && cam.position.distanceTo(p) < 2.4) { hide.array[i] = 1; continue; } const px = (1.3 * k) / cam.position.distanceTo(p); if (px < 20) continue; if (fr.planes.every((pl) => pl.distanceToPoint(p) > -1)) pick.push([i, px]); }
      pick.sort((a, b) => b[1] - a[1]); const count = POSES.map(() => 0);
      for (const [i] of pick.slice(0, NEAR)) {
        hide.array[i] = 1; const f = i >= seats.length, q = f ? PITCHSIDE[i - seats.length] : null, s = seats[i], r = rnd(i, 6), joy = f ? 0 : thrill(t, rnd(i, 14), rnd(i, 5));
        const o = f ? (q![4] > .4 ? 1 : 2) : joy > .02 ? (r < .5 ? 4 : r < .78 ? 5 : 3) : r < .50 ? 0 : r < .80 ? 1 : r < .93 ? 2 : 3, h = .93 + .12 * rnd(i, 1), nr = near[o], c = count[o]++;
        const y = joy > .02 ? -.42 * (1 - joy) + Math.abs(Math.sin(t * (6 + rnd(i, 5) * 2) + r * 20)) * .16 * joy : f ? 0 : .02 * Math.sin(t * (3 + 3 * rnd(i, 5)) + r * 40), sway = Math.sin(t * (1.8 + 2 * rnd(i, 5)) + r * 30) * .16;
        nr.m.setMatrixAt(c, M.compose(q ? P.set(q[0], 0, q[1]) : P.set(s[0] / 100, s[1] / 100 + y, s[2] / 100), Q.setFromAxisAngle(Y, (q ? q[2] : s[3] / 1000 + (rnd(i, 2) - .5) * .5) + sway), S.setScalar(h)));
        nr.m.setColorAt(c, C.set(q ? q[3] : SHIRTS[Math.floor(rnd(i, 3) * SHIRTS.length)]).multiplyScalar(q ? .8 : .7 + .6 * rnd(i, 4))); for (let j = 0; j < 3; j++) { nr.skin.array[c * 3 + j] = skin[i * 3 + j] * 1.15; nr.hair.array[c * 3 + j] = hair[i * 3 + j]; }
        nr.style.array[c * 3] = !f && rnd(i, 11) < .2 ? 1 : 0; nr.style.array[c * 3 + 1] = rnd(i, 12); nr.style.array[c * 3 + 2] = rnd(i, 13);
      }
      hide.needsUpdate = true; near.forEach((nr, o) => { nr.m.count = count[o]; nr.m.visible = count[o] > 0; nr.m.instanceMatrix.needsUpdate = nr.m.instanceColor!.needsUpdate = nr.skin.needsUpdate = nr.hair.needsUpdate = nr.style.needsUpdate = true; });
    };
    return { mesh: group, update };
  }, [raw, people]);
};
