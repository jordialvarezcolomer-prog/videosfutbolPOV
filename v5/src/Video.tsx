import { AbsoluteFill, Html5Audio, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import * as THREE from "three";
import { MatchScene } from "./scene/MatchScene";
import type { Shot } from "./data/shots";
import { Hud2007 } from "../../asset-library/broadcast_packages/tv_2007/Hud2007";
import { BEATEN, TOUCHES } from "./data/goal";
export type VideoProps = { shots: Shot[]; ambientAudio: boolean; /** revisió: només aquests fotogrames */ list?: number[] };
export const GoalVideo: React.FC<VideoProps> = ({ shots, ambientAudio, list }) => {
  const now = useCurrentFrame(), frame = list ? list[now] : now, { width, height, fps } = useVideoConfig(), shot = shots[0], u = frame / shot.frames, t = shot.t[0] + (shot.t[1] - shot.t[0]) * u;
  return (<AbsoluteFill style={{ background: "black" }}>
    <ThreeCanvas width={width} height={height} shadows={{ type: THREE.PCFShadowMap }} dpr={1} gl={{ antialias: false, toneMapping: THREE.NoToneMapping }} camera={{ fov: 50, near: .05, far: 260 }}><MatchScene shot={shot} u={u} t={t} seconds={frame / fps} /></ThreeCanvas>
    <Hud2007 home="BAR" away="GET" score={[1, 0]} clock={`28:${String(Math.floor(13 + t)).padStart(2, "0")}`} scanlines={false} />
    {ambientAudio ? <>
      {/* el públic puja un graó amb cada defensa superat */}
      <Html5Audio src={staticFile("audio/crowd_loop.wav")} loop volume={(f) => Math.min(1, .6 + BEATEN.reduce((a, b) => a + .2 * Math.min(1, Math.max(0, (f / fps - b) / .5)), 0))} />
      {TOUCHES.filter((k) => k.t < shot.t[1]).map((k) => <Sequence key={k.t} from={Math.round(k.t * fps)} layout="none"><Html5Audio src={staticFile("audio/touch.wav")} volume={.8} /></Sequence>)}
    </> : null}
  </AbsoluteFill>);
};
