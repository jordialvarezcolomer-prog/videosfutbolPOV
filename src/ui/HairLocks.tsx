import { sample, TRACKS } from "../engine/choreography";
const h = (i: number, k: number) => { const s = Math.sin(i * 91.7 + k * 47.3) * 43758.5; return s - Math.floor(s); };
/** Mechones en la periferia del POV: se mecen con la zancada y se desplazan con los giros. Determinista. */
export const HairLocks: React.FC<{ t: number; width: number; height: number }> = ({ t, width, height }) => {
  const m = sample(TRACKS.messi, t), turn = (m.yaw - sample(TRACKS.messi, t - .1).yaw) * 260, w = m.phase * 4 * Math.PI, k = Math.min(1, m.v / 6);
  return (<svg width={width} height={height} style={{ position: "absolute", filter: "blur(7px)" }}>
    {Array.from({ length: 54 }, (_, i) => {
      const side = h(i, 1) < .5 ? 0 : 1, edge = h(i, 2) ** 1.8 * .30, x = (side ? 1 - edge : edge) * width, len = height * (.10 + .24 * h(i, 3)) * (1 - edge * 1.9), lag = h(i, 4) * 1.2;
      const sw = Math.sin(w - lag) * 26 * k + Math.sin(w / 2 - lag) * 20 * k + turn, up = Math.sin(w - lag - .6) * 30 * k, dir = side ? -1 : 1, b = 5 + 9 * h(i, 5), tip = x + dir * (18 + 60 * h(i, 6)) + sw, c = 22 + 26 * h(i, 7);
      return <path key={i} d={`M${x - b},-20 C${x - b + sw * .2},${len * .4} ${x + sw * .5},${len * .7} ${tip},${len - up} C${x + b + sw * .5},${len * .7} ${x + b + sw * .2},${len * .4} ${x + b},-20Z`} fill={`rgb(${c * 1.5},${c},${c * .72})`} opacity={.82} />;
    })}
  </svg>);
};
