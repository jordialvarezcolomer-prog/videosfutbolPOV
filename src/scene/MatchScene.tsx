import { useMemo, useRef } from "react";
import * as THREE from "three";
import { useFrame, useLoader, useThree } from "@react-three/fiber";
import { useGLTF, useTexture } from "@react-three/drei";
import { staticFile } from "remotion";
import { ACTORS } from "../data/goal";
import type { Shot } from "../data/shots";
import { Actor, buildClips } from "../engine/Actor";
import { ballAt, ballRoll, NET, sample, TRACKS } from "../engine/choreography";
import { nodeOf } from "../engine/net";
import { placeCamera } from "./cameras";
import { useCrowd } from "./Crowd";
import { Blur, Lens, MAX_ACTORS, Post } from "./post";
import { Contacts, Divots, NEAR_CONTACTS } from "./turf";

const url = (m: string) => staticFile(`characters/${m}/${m.split("/").pop()}.glb`);
/** useLoader comparte una instancia por clase: clase propia para no cambiar el tipo de respuesta de las demás cargas. */
class BinLoader extends THREE.FileLoader { constructor(m?: THREE.LoadingManager) { super(m); this.setResponseType("arraybuffer"); } }
const IDS = Object.keys(ACTORS), LIMBS = ["wrist_L", "wrist_R", "foot_L", "foot_R"];
/** Obturador: fracción del intervalo entre fotogramas que queda expuesta. */
const SHUTTER = .9;

/** Luz de borde: los focos que quedan detrás del jugador perfilan hombros, pelo y camiseta. */
function rimLight(mat: THREE.Material) {
  const m = mat as THREE.MeshStandardMaterial; if (m.userData.rim) return; m.userData.rim = true;
  m.onBeforeCompile = (s) => { s.fragmentShader = s.fragmentShader.replace("#include <opaque_fragment>", `
    #if NUM_DIR_LIGHTS > 0
    { vec3 rv=normalize(vViewPosition);float rf=pow(1.-saturate(dot(normal,rv)),2.6);vec3 rs=vec3(0.);
      #pragma unroll_loop_start
      for ( int i = 0; i < NUM_DIR_LIGHTS; i ++ ) { rs+=directionalLights[ i ].color*saturate(dot(normal,directionalLights[ i ].direction)+.25)*saturate(.35-dot(rv,directionalLights[ i ].direction)*1.1); }
      #pragma unroll_loop_end
      outgoingLight+=rs*rf*(diffuseColor.rgb*.75+.10)*.85; }
    #endif
    #include <opaque_fragment>`); };
}
function knotsOf(base: Float32Array) {                 // cada cuerda es una cinta p-w, q-w, q+w, p+w: el punto medio de cada extremo es su nudo
  const out = new Int32Array(base.length / 3); let miss = 0;
  for (let i = 0; i < out.length; i += 4) for (const [a, b] of [[0, 3], [1, 2]]) { const m = [0, 1, 2].map((c) => (base[(i + a) * 3 + c] + base[(i + b) * 3 + c]) / 2); let k = -1; for (const e of [0, .008, -.008]) for (const g of [0, .008, -.008]) for (const h of [0, .008, -.008]) if (k < 0) k = nodeOf(NET, m[0] + e, m[1] + g, m[2] + h); if (k < 0) { miss++; k = 0; } out[i + a] = out[i + b] = k; }
  if (miss) console.warn("nudos de red sin pareja:", miss); return out;
}
const STADIUM = staticFile("stadiums/camp_nou_2007.glb"), ANIM = staticFile("animations/football_core.glb"), BALL = staticFile("props/ball_t90_aerow2_0607.glb"), FLAG = staticFile("props/assistant_flag.glb");

/** Reflejos del estadio nocturno: cielo oscuro, anillo de focos y césped. */
function useStadiumEnvironment() {
  const gl = useThree((s) => s.gl);
  return useMemo(() => {
    const sc = new THREE.Scene(); const add = (g: THREE.BufferGeometry, c: THREE.ColorRepresentation, k: number, p: [number, number, number]) => {
      const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k), side: THREE.DoubleSide })); m.position.set(...p); sc.add(m); return m; };
    add(new THREE.SphereGeometry(50, 32, 16), "#141a2a", 1, [0, 0, 0]);
    add(new THREE.CylinderGeometry(30, 22, 16, 32, 1, true), "#3a3440", 1.0, [0, 5, 0]);
    add(new THREE.CircleGeometry(40, 32), "#3c5a26", .9, [0, -2, 0]).rotation.x = -Math.PI / 2;
    for (let i = 0; i < 20; i++) { const a = (i / 20) * Math.PI * 2; const p = add(new THREE.PlaneGeometry(4.5, 1.6), "#fff6e6", 20, [Math.cos(a) * 28, 17, Math.sin(a) * 28]); p.lookAt(0, 0, 0); }
    const g = new THREE.PMREMGenerator(gl); const rt = g.fromScene(sc, .02); g.dispose(); return rt.texture;
  }, [gl]);
}

function useStadium() {
  const { scene } = useGLTF(STADIUM); const [detail, normal] = useTexture([staticFile("stadiums/grass_detail.jpg"), staticFile("stadiums/grass_normal.jpg")]);
  return useMemo(() => {
    const st = scene.clone(true); let net: THREE.Mesh | undefined;
    for (const t of [detail, normal]) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; t.needsUpdate = true; }
    st.traverse((o) => {
      const m = o as THREE.Mesh; if (!m.isMesh) return; const mat = m.material as THREE.MeshStandardMaterial;
      m.receiveShadow = /pitch|surround/.test(mat.name); m.castShadow = /goal_post/.test(mat.name);
      if (mat.map) mat.map.anisotropy = 16;
      if (mat.name === "crowd") { mat.map!.wrapS = mat.map!.wrapT = THREE.RepeatWrapping; mat.emissiveMap = mat.map; mat.emissive.set("#ffffff"); mat.emissiveIntensity = .85; mat.side = THREE.DoubleSide; mat.color.set("#8a8a90"); }
      if (mat.name === "signs_emissive") { mat.side = THREE.DoubleSide; mat.emissiveMap = mat.map; mat.emissive.set("#ffffff"); mat.emissiveIntensity = .8; mat.map!.wrapS = THREE.RepeatWrapping; }
      if (mat.name === "boards") { mat.side = THREE.DoubleSide; mat.emissiveMap = mat.map; mat.emissive.set("#ffffff"); mat.emissiveIntensity = .22; }
      if (/net|corner|bench|roof|concrete|seats|stand_steps|rail/.test(mat.name)) { mat.side = THREE.DoubleSide; if (/roof/.test(mat.name)) m.material = new THREE.MeshBasicMaterial({ color: "#161a26", side: THREE.DoubleSide }); }
      if (m.name === "net_R") { net = m; m.geometry = m.geometry.clone(); m.geometry.userData.base = (m.geometry.attributes.position.array as Float32Array).slice(); }
      if (mat.name === "pitch") {
        mat.envMapIntensity = .5;
        mat.onBeforeCompile = (s) => {
          s.uniforms.uDet = { value: detail }; s.uniforms.uNor = { value: normal };
          s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vW;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvW=(modelMatrix*vec4(position,1.)).xyz;");
          s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec3 vW;uniform sampler2D uDet,uNor;")
            .replace("#include <map_fragment>", `#include <map_fragment>
              float gd=distance(cameraPosition,vW);float gk=1.-smoothstep(8.,45.,gd);
              vec3 d1=texture2D(uDet,vW.xz*.95).rgb,d2=texture2D(uDet,vec2(vW.z,-vW.x)*.37).rgb;
              float ln=smoothstep(.25,.5,diffuseColor.b);// a media y larga distancia: matas, calvas y pisadas en vez de un verde liso
              vec3 f1=texture2D(uDet,vW.xz*.21).rgb,f2=texture2D(uDet,vec2(vW.z,vW.x)*.063+.37).rgb;float fk=1.-smoothstep(90.,170.,gd);
              vec3 far=vec3(.82)*mix(vec3(1.),.52+f1*.62+(f2-.42)*.42,fk);
              vec2 cell=floor(vW.xz*1.7),fr2=fract(vW.xz*1.7)-.5;float rn=fract(sin(dot(cell,vec2(127.1,311.7)))*43758.5),rm=fract(rn*57.3);
              float dv=step(.93,rn)*smoothstep(.16,.05,length((fr2-vec2(rm-.5,rn*8.-7.7)*.3)*vec2(1.,1.7)));
              diffuseColor.rgb*=mix(far,mix((d1*.8+d2*.7)*1.12,vec3(.62)+d1*.3,ln),gk);
              diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.060,.052,.024),dv*.55*(1.-ln)*fk);`)
            .replace("#include <normal_fragment_maps>", `#include <normal_fragment_maps>
              vec3 gn=texture2D(uNor,vW.xz*.95).xyz*2.-1.;vec3 gm=texture2D(uNor,vec2(vW.z,vW.x)*.31+.21).xyz*2.-1.;normal=normalize(normal+(viewMatrix*vec4(gn.x,0.,-gn.y,0.)).xyz*1.15*gk+(viewMatrix*vec4(gm.x,0.,-gm.y,0.)).xyz*.55*(1.-smoothstep(40.,120.,gd)));`)
            .replace("#include <roughnessmap_fragment>", `// brizna tumbada = más brillo; tierra y mata densa = mate
              float roughnessFactor=clamp(.96-dot(texture2D(uDet,vW.xz*.95).rgb,vec3(.34))*.42*gk-(texture2D(uDet,vW.xz*.021+.6).g-.4)*.35,.45,1.);`);
        };
      }
    });
    return { st, net };
  }, [scene, detail, normal]);
}

/** Halo de los focos: torres de esquina y borde superior del anillo. */
function useGlow() {
  return useMemo(() => {
    const n = 64, d = new Uint8Array(n * n * 4); for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const r = Math.hypot(x - 31.5, y - 31.5) / 31.5, a = Math.max(0, 1 - r); d.set([255, 246, 226, Math.min(255, 255 * (a ** 3.2 + (r < .16 ? 1 : 0)))], (y * n + x) * 4); }
    const tex = new THREE.DataTexture(d, n, n); tex.magFilter = THREE.LinearFilter; tex.needsUpdate = true; const g = new THREE.Group(), m = new THREE.SpriteMaterial({ map: tex, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, color: new THREE.Color(1.6, 1.55, 1.45) });
    const add = (x: number, y: number, z: number, s: number) => { const p = new THREE.Sprite(m); p.position.set(x, y, z); p.scale.setScalar(s); g.add(p); };
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) for (let i = 0; i < 4; i++) for (let j = 0; j < 3; j++) add(sx * (82 - i * 1.5), 69 + j * 1.9, sz * (62.5 + i * 1.5), 5);
    return g;
  }, []);
}

const BLADES = 64000, FIELD = 2.6;
/** Césped 3D alrededor de la zona de acción. Cada brizna sale de un hash de su celda: no "nada" al mover la cámara. */
function useBlades() {
  return useMemo(() => {
    const g = new THREE.BufferGeometry(); const w = .0021;
    g.setAttribute("position", new THREE.Float32BufferAttribute([-w, 0, 0, w, 0, 0, -w * .75, .5, 0, w * .75, .5, 0, 0, 1, 0], 3)); g.setIndex([0, 1, 2, 2, 1, 3, 2, 3, 4]);
    g.setAttribute("normal", new THREE.Float32BufferAttribute(Array(5).fill([0, 1, 0]).flat(), 3));
    const m = new THREE.MeshLambertMaterial({ color: "#ffffff", side: THREE.DoubleSide }), uC = { value: Array.from({ length: NEAR_CONTACTS }, () => new THREE.Vector4(0, 0, 1, 0)) };
    m.onBeforeCompile = (s) => {
      s.vertexShader = s.vertexShader.replace("#include <common>", `#include <common>\nvarying float vH,vK;uniform vec4 uC[${NEAR_CONTACTS}];`).replace("#include <begin_vertex>", `vec3 transformed=position;vH=position.y;vec2 root=(modelMatrix*instanceMatrix*vec4(0.,0.,0.,1.)).xz;vK=1.;for(int i=0;i<${NEAR_CONTACTS};i++){float q=length(root-uC[i].xy)/uC[i].z;vK*=1.-uC[i].w*.8*pow(max(0.,1.-q),.8);}transformed.z+=position.y*position.y*.35;`); s.uniforms.uC = uC;
      s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying float vH,vK;").replace("#include <color_fragment>", "#include <color_fragment>\ndiffuseColor.rgb*=mix(.35,1.25,vH)*vK;").replace("#include <normal_fragment_begin>", "#include <normal_fragment_begin>\nnormal=normalize((viewMatrix*vec4(0.,1.,0.,0.)).xyz);");
    };
    const mesh = new THREE.InstancedMesh(g, m, BLADES); mesh.receiveShadow = true; mesh.frustumCulled = false; mesh.userData.uC = uC; mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(BLADES * 3), 3); return mesh;
  }, []);
}
const hash = (x: number, y: number, k: number) => { const s = Math.sin(x * 127.1 + y * 311.7 + k * 74.7) * 43758.5453; return s - Math.floor(s); };
const M = new THREE.Matrix4(), QQ = new THREE.Quaternion(), EE = new THREE.Euler(), P = new THREE.Vector3(), SS = new THREE.Vector3(), COL = new THREE.Color();
function fillBlades(mesh: THREE.InstancedMesh, cx: number, cz: number) {
  const step = (2 * FIELD) / Math.sqrt(BLADES), n = Math.floor(Math.sqrt(BLADES)), ox = Math.round(cx / step), oz = Math.round(cz / step), key = `${ox},${oz}`;
  if (mesh.userData.key === key) return; mesh.userData.key = key; let i = 0;
  for (let a = 0; a < n; a++) for (let b = 0; b < n; b++) {
    const gx = ox + a - (n >> 1), gz = oz + b - (n >> 1), x = (gx + hash(gx, gz, 1)) * step, z = (gz + hash(gx, gz, 2)) * step, r = Math.hypot(x - cx, z - cz) / FIELD;
    const h = (.016 + .017 * hash(gx, gz, 3)) * (1 - Math.min(1, r) ** 4); EE.set((hash(gx, gz, 4) - .5) * .7, hash(gx, gz, 5) * 6.283, 0);
    mesh.setMatrixAt(i, M.compose(P.set(x, 0, z), QQ.setFromEuler(EE), SS.set(1.5, Math.max(h, 1e-4), h)));
    const band = Math.floor((x + 52.5) / 5.25) % 2 === 0 ? 1.12 : .9, k = band * (.75 + .5 * hash(gx, gz, 6)); mesh.setColorAt(i++, COL.setRGB(.082 * k, .150 * k, .030 * k));
  }
  mesh.count = i; mesh.instanceMatrix.needsUpdate = true; mesh.instanceColor!.needsUpdate = true;
}

export const MatchScene: React.FC<{ shot: Shot; u: number; t: number; seconds: number }> = ({ shot, u, t, seconds }) => {
  const anim = useGLTF(ANIM), models = useGLTF(IDS.map((i) => url(ACTORS[i].model))), ballG = useGLTF(BALL), flagG = useGLTF(FLAG);
  const motionBuf = useLoader(BinLoader, staticFile("animations/messi_getafe_motion.bin")) as unknown as ArrayBuffer;
  const { scene, camera, gl } = useThree(); const post = useRef<Post | null>(null), frame = useRef<{ lens: Lens; blur: Blur } | null>(null), contacts = useMemo(() => new Contacts(), []), divots = useMemo(() => new Divots(), []); const env = useStadiumEnvironment(); const { st, net } = useStadium(); const blades = useBlades(); const crowd = useCrowd(); const glow = useGlow();
  const actors = useMemo(() => { const c = buildClips(anim), mo = new Int16Array(motionBuf); return Object.fromEntries(IDS.map((id, i) => [id, new Actor(id, models[i], c, TRACKS[id], mo)])); }, [anim, models, motionBuf]);
  useMemo(() => { for (const a of Object.values(actors)) for (const [n, m] of Object.entries(a.meshes)) if (!/eyes|teeth|lashes|brows/.test(n)) rimLight(m.material as THREE.Material); }, [actors]);
  const ball = useMemo(() => { const b = ballG.scene.clone(true); b.traverse((o) => { o.castShadow = true; }); return b; }, [ballG]);
  const lights = useMemo(() => {
    const g = new THREE.Group(); const L: THREE.DirectionalLight[] = [];
    for (const [x, z, k, sh] of [[-58, -46, 2.3, 1], [58, 46, 2.1, 1], [58, -46, 1.7, 1], [-58, 46, 1.7, 1]] as const) {
      const l = new THREE.DirectionalLight("#fff3e0", k); l.userData.off = [x, 52, z]; g.add(l, l.target); L.push(l);
      if (sh) { l.castShadow = true; l.shadow.mapSize.set(2048, 2048); const c = l.shadow.camera; c.near = 10; c.far = 160; l.shadow.bias = -.0004; l.shadow.normalBias = .015; l.shadow.radius = 2.2; }
    }
    return { g, L };
  }, []);
  useMemo(() => { const h = actors.linier?.bones.get("wrist_R"); if (h && !h.getObjectByName("flagprop")) { const f = flagG.scene.clone(true); f.name = "flagprop"; f.rotation.set(Math.PI, 0, 0); f.position.set(-.06, -.05, .03); h.add(f); } }, [actors, flagG]);

  useFrame(() => {
    scene.environment = env; scene.environmentIntensity = .42; scene.background = COL.set("#070b18").clone();
    const cam = camera as THREE.PerspectiveCamera; const pov = shot.cam.type === "pov";
    const step = (shot.t[1] - shot.t[0]) / shot.frames, tp = t - step * SHUTTER, limbAt = (n: string) => new THREE.Vector3().setFromMatrixPosition(actors.messi.bones.get(n)!.matrixWorld);
    actors.messi.update(tp, { lookAtBall: .5, spread: shot.cam.type === "pov" ? .5 : 0 }); actors.messi.group.updateMatrixWorld(true); placeCamera(cam, shot, u - SHUTTER / shot.frames, tp, seconds - SHUTTER / 60, actors);
    const prev = new THREE.Matrix4().multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse), before = LIMBS.map(limbAt);
    actors.messi.update(t, { lookAtBall: .5, spread: shot.cam.type === "pov" ? .5 : 0 }); actors.messi.group.updateMatrixWorld(true);
    const view = placeCamera(cam, shot, u, t, seconds, actors), close = view.close;
    crowd.update(t, cam);
    const fr = new THREE.Frustum().setFromProjectionMatrix(M.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse)), sph = new THREE.Sphere();
    for (const id of IDS) {
      const a = actors[id]; if (id !== "messi") { a.update(t); a.group.updateMatrixWorld(true); } sph.center.copy(a.group.position).setY(1); sph.radius = 2.4; a.group.visible = id === "messi" || fr.intersectsSphere(sph);
      const cast = a.group.position.distanceTo(actors.messi.group.position) < (close ? 13 : 27); if (a.group.userData.cast !== cast) { a.group.userData.cast = cast; for (const [n, m] of Object.entries(a.meshes)) m.castShadow = cast && !/lashes|brows|teeth|eyes/.test(n); }      // fuera del mapa de sombras no hace falta dibujarlo
      const far = cam.position.distanceTo(a.group.position) * Math.tan((cam.fov * Math.PI) / 360) > 6; for (const n of ["lashes", "teeth"]) if (a.meshes[n]) a.meshes[n].visible = !far;
    }
    const me = actors.messi.meshes; if (me.jersey) me.jersey.visible = !pov;      // en primera persona se ven mangas, manos, piernas y botas; nunca pelo ni pecho
    for (const n of ["head", "hair", "eyes", "teeth", "lashes", "brows"]) if (me[n]) { me[n].visible = me[n].visible && !pov; } if (!pov) for (const n of ["head", "hair", "eyes", "brows"]) if (me[n]) me[n].visible = true;
    const b = ballAt(t), b2 = ballAt(t + .02), dir = new THREE.Vector3(b2[0] - b[0], 0, b2[2] - b[2]); ball.position.set(...b);
    if (dir.lengthSq() > 1e-8) { dir.normalize(); ball.quaternion.setFromAxisAngle(new THREE.Vector3(dir.z, 0, -dir.x), ballRoll(t) / .11); }
    const focus = actors.messi.group.position, half = close ? 11 : 24;
    for (const l of lights.L) { const o = l.userData.off as number[]; l.target.position.set(focus.x, 0, focus.z); l.position.set(focus.x + o[0], o[1], focus.z + o[2]); if (l.castShadow) { const c = l.shadow.camera; c.left = c.bottom = -half; c.right = c.top = half; c.updateProjectionMatrix(); } }
    blades.visible = close && cam.position.y < 2.6; if (blades.visible) { const d = cam.getWorldDirection(P).clone().setY(0).normalize(); fillBlades(blades, cam.position.x + d.x * FIELD * .8, cam.position.z + d.z * FIELD * .8); }
    if (net) {                                        // tela simulada: cada cuerda sigue a sus dos nudos
      const pos = net.geometry.attributes.position as THREE.BufferAttribute, base = net.geometry.userData.base as Float32Array, idx = (net.geometry.userData.knots ??= knotsOf(base)) as Int32Array, f = Math.max(0, Math.min(NET.frames.length - 1.001, (t - NET.t0) * NET.hz)), i0 = Math.floor(f), w = f - i0, A = NET.frames[i0], B = NET.frames[i0 + 1];
      for (let i = 0; i < pos.count; i++) for (let c = 0; c < 3; c++) { const k = idx[i] * 3 + c; pos.array[i * 3 + c] = base[i * 3 + c] + (A[k] + (B[k] - A[k]) * w - NET.base[k]); } pos.needsUpdate = true;
    }
    divots.update(t); contacts.update(actors, ball.position, cam.position); (blades.userData.uC.value as THREE.Vector4[]).forEach((v, k) => v.copy(contacts.near[k]));

    // estado en el instante anterior del obturador, para el desenfoque de movimiento
    const near = IDS.filter((id) => actors[id].group.visible).map((id) => { const a = sample(TRACKS[id], t), c = sample(TRACKS[id], tp); return { d: Math.hypot(a.x - cam.position.x, a.z - cam.position.z), v: new THREE.Vector4(a.x, a.z, a.x - c.x, a.z - c.z) }; }).sort((a, b) => a.d - b.d).slice(0, MAX_ACTORS).map((q) => q.v);
    const limbs = LIMBS.map((n, k) => { const c = limbAt(n); return { c: new THREE.Vector4(c.x, c.y, c.z, n.startsWith("wrist") ? .2 : .17), d: c.clone().sub(before[k]) }; });
    const lens = { focus: view.focus, bokeh: view.bokeh }; frame.current = { lens, blur: { prev, actors: near, limbs: close ? limbs : [], ball: { now: ball.position.clone(), before: new THREE.Vector3(...ballAt(tp)) } } };
  }, -1);
  useFrame(() => {
    const cam = camera as THREE.PerspectiveCamera, f = frame.current; if (!f) return; if (!post.current) { const v = gl.getDrawingBufferSize(new THREE.Vector2()); post.current = new Post(v.x, v.y); }
    post.current.render(gl, scene, cam, f.lens, f.blur, { seed: Math.round(seconds * 60) % 97, exposure: 1.38, vignette: shot.cam.type === "tv" ? .18 : .30 });
  }, 1);

  return (<>
    <primitive object={st} /><primitive object={lights.g} /><primitive object={ball} /><primitive object={blades} /><primitive object={crowd.mesh} /><primitive object={glow} /><primitive object={contacts.mesh} /><primitive object={divots.mesh} />
    {IDS.map((id) => <primitive key={id} object={actors[id].group} />)}
  </>);
};
