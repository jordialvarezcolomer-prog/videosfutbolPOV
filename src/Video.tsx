import { AbsoluteFill, Html5Audio, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import * as THREE from "three";
import { MatchScene } from "./scene/MatchScene";
import type { Shot } from "./data/shots";
import { Subtitles, Word } from "./ui/Subtitles";
import { Hud2007 } from "../asset-library/broadcast_packages/tv_2007/Hud2007";
import { HairLocks } from "./ui/HairLocks";
import captions from "./data/captions.json";
import { NET_T, SHOT_T, TOUCHES } from "./data/goal";

export type VideoProps = { shots: Shot[]; showSubtitles: boolean; ambientAudio: boolean };

/** Reloj de emisión: el gol llega en el minuto 28. */
const clock = (t: number) => `28:${String(Math.floor(12 + t)).padStart(2, "0")}`;

export const GoalVideo: React.FC<VideoProps> = ({ shots, showSubtitles, ambientAudio }) => {
  const frame = useCurrentFrame(), { width, height, fps } = useVideoConfig(); let start = 0, i = 0;
  while (i < shots.length - 1 && frame >= start + shots[i].frames) start += shots[i++].frames;
  const shot = shots[i], u = Math.min(1, (frame - start) / shot.frames), t = shot.t[0] + (shot.t[1] - shot.t[0]) * u, tv = shot.cam.type === "tv", slow = (shot.t[1] - shot.t[0]) / (shot.frames / fps);
  const flash = Math.max(0, 1 - (frame - start) / 3) * .10;
  return (<AbsoluteFill style={{ background: "black" }}>
    <AbsoluteFill style={{ filter: tv ? "saturate(.82) contrast(1.12) brightness(1.06) blur(1.1px)" : slow < .5 ? "contrast(1.2) saturate(1.2)" : "contrast(1.16) saturate(1.18)" }}>
      <ThreeCanvas width={width} height={height} shadows={{ type: THREE.PCFShadowMap }} dpr={1} gl={{ antialias: true, toneMapping: THREE.AgXToneMapping, toneMappingExposure: 1.55 }} camera={{ fov: 50, near: .05, far: 260 }}>
        <MatchScene shot={shot} u={u} t={t} seconds={frame / fps} />
      </ThreeCanvas>
    </AbsoluteFill>
    <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 46%,transparent 52%,rgba(0,0,0,.5) 100%)" }} />
    {shot.cam.type === "pov" ? <HairLocks t={t} width={width} height={height} /> : null}
    <AbsoluteFill style={{ background: "white", opacity: i ? flash : 0 }} />
    {tv ? <Hud2007 home="BAR" away="GET" score={[1, 0]} clock={clock(t)} /> : null}
    {showSubtitles ? <Subtitles words={captions as Word[]} /> : null}
    {ambientAudio ? <GoalAudio shots={shots} fps={fps} /> : null}
  </AbsoluteFill>);
};

/** Pistas de ambiente. Los golpeos salen de TOUCHES/SHOT_T, así que siguen al montaje automáticamente. */
const GoalAudio: React.FC<{ shots: Shot[]; fps: number }> = ({ shots, fps }) => {
  const total = shots.reduce((s, x) => s + x.frames, 0); const ev: { f: number; src: string; vol: number }[] = []; let start = 0, roar = -1;
  shots.forEach((s, i) => {
    const d = s.t[1] - s.t[0], rate = d / (s.frames / fps), at = (t: number) => (t >= s.t[0] && t < s.t[1] ? start + Math.round(((t - s.t[0]) / d) * s.frames) : null);
    for (const k of TOUCHES) { const f = at(k); if (f !== null) ev.push({ f, src: "touch", vol: rate < .5 ? .5 : .75 }); }
    const sh = at(SHOT_T); if (sh !== null) ev.push({ f: sh, src: "kick", vol: 1 }); const n = at(NET_T); if (n !== null) { ev.push({ f: n, src: "net", vol: .8 }); if (roar < 0) roar = n; }
    if (rate < .5) { ev.push({ f: start, src: "whoosh", vol: .6 }, { f: start, src: "heartbeat", vol: .9 }); } else if (i) ev.push({ f: Math.max(0, start - 3), src: "cut", vol: .22 });
    start += s.frames;
  });
  return (<>
    <Html5Audio src={staticFile("audio/crowd_loop.wav")} loop volume={(f) => .30 + .30 * Math.min(1, f / total)} />
    {roar >= 0 ? <Sequence from={roar} layout="none"><Html5Audio src={staticFile("audio/crowd_roar.wav")} volume={.95} /></Sequence> : null}
    {ev.map((e, k) => <Sequence key={k} from={e.f} layout="none"><Html5Audio src={staticFile(`audio/${e.src}.wav`)} volume={e.vol} /></Sequence>)}
  </>);
};
