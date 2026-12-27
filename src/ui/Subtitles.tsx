import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
export type Word = { text: string; start: number; end: number };           // segundos de vídeo
/** Subtítulo cinético palabra a palabra: muestra la ventana de 3 palabras alrededor de la actual. */
export const Subtitles: React.FC<{ words: Word[] }> = ({ words }) => {
  const f = useCurrentFrame(), { fps } = useVideoConfig(), s = f / fps; const i = words.findIndex((w) => s >= w.start && s < w.end); if (i < 0) return null;
  const g = Math.floor(i / 3) * 3;
  return (<div style={{ position: "absolute", left: 60, right: 60, bottom: 470, textAlign: "center", fontFamily: "Inter, Arial, sans-serif", fontWeight: 900, fontSize: 92, lineHeight: 1.05, textTransform: "uppercase", color: "white", WebkitTextStroke: "10px #0b0d16", paintOrder: "stroke fill" }}>
    {words.slice(g, g + 3).map((w, k) => { const on = g + k === i; const p = interpolate(s, [w.start, w.start + .1], [.82, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
      return <span key={k} style={{ display: "inline-block", margin: "0 14px", color: on ? "#ffd23c" : "white", transform: `scale(${on ? p * 1.08 : 1})` }}>{w.text}</span>; })}
  </div>);
};
