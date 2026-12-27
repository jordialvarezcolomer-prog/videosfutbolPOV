/** Grafismo televisivo estilo 2007 (diseño propio, sin logotipos de cadena). */
export type HudProps = { home: string; away: string; score: [number, number]; clock: string; banner?: string; scanlines?: boolean };
const cell = (bg: string, w?: number): React.CSSProperties => ({ background: bg, padding: "0 16px", height: 54, display: "flex", alignItems: "center", justifyContent: "center", minWidth: w, borderTop: "2px solid rgba(255,255,255,.45)", borderBottom: "2px solid rgba(0,0,0,.35)" });
export const Hud2007: React.FC<HudProps> = ({ home, away, score, clock, banner, scanlines }) => (
  <div style={{ position: "absolute", inset: 0, fontFamily: "Arial, Liberation Sans, sans-serif", fontWeight: 700, color: "white", fontSize: 34 }}>
    <div style={{ position: "absolute", top: 150, left: 44, display: "flex", boxShadow: "0 4px 10px rgba(0,0,0,.4)" }}>
      <div style={cell("linear-gradient(#26408f,#14235a)")}>{home}</div><div style={cell("linear-gradient(#f4f4f4,#c9ccd4)", 96)}><span style={{ color: "#14183a" }}>{score[0]} - {score[1]}</span></div>
      <div style={cell("linear-gradient(#26408f,#14235a)")}>{away}</div><div style={cell("linear-gradient(#c62034,#7c1020)", 120)}>{clock}</div>
    </div>
    {banner ? <div style={{ position: "absolute", bottom: 330, left: 60, ...cell("linear-gradient(90deg,#14235a,#26408f 70%,transparent)"), paddingRight: 120, fontSize: 40, height: 70 }}>{banner}</div> : null}
    {scanlines ? <div style={{ position: "absolute", inset: 0, background: "repeating-linear-gradient(0deg,rgba(0,0,0,.06) 0 2px,transparent 2px 5px)" }} /> : null}
  </div>
);
