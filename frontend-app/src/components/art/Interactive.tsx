import { useEffect, useState } from "react";
import { Activity, Database, FlaskConical, GitBranch, Lightbulb, Network, RotateCcw } from "lucide-react";
import "./interactive.css";

/* All artwork here is original. The graph and curves are illustrative, not real data. */

type N = { id: string; label: string; role: string; x: number; y: number };
const NODES: N[] = [
  { id: "pump", label: "Pump speed", role: "Controllable setting", x: 70, y: 70 },
  { id: "flow", label: "Coolant flow", role: "Process variable", x: 200, y: 150 },
  { id: "load", label: "Line load", role: "Controllable setting", x: 70, y: 230 },
  { id: "temp", label: "Coolant temp", role: "Process variable", x: 340, y: 90 },
  { id: "wind", label: "Winding temp", role: "Sensor", x: 470, y: 160 },
  { id: "vib", label: "Vibration", role: "Sensor", x: 350, y: 250 },
  { id: "out", label: "Output", role: "Target", x: 580, y: 100 },
];
const EDGES: [string, string][] = [["pump", "flow"], ["load", "flow"], ["flow", "temp"], ["temp", "wind"], ["flow", "vib"], ["wind", "out"], ["vib", "out"]];
const pos = (id: string) => NODES.find((n) => n.id === id)!;

function depths(start: string) {
  const d: Record<string, number> = { [start]: 0 }; const q = [start];
  while (q.length) { const c = q.shift()!; EDGES.filter(([a]) => a === c).forEach(([, b]) => { if (d[b] === undefined) { d[b] = d[c] + 1; q.push(b); } }); }
  return d;
}

export function CausalPlayground() {
  const [src, setSrc] = useState<string | null>(null), [hover, setHover] = useState<string | null>(null);
  const [run, setRun] = useState(0);
  const dp = src ? depths(src) : {};
  const [reached, setReached] = useState<string[]>([]);
  useEffect(() => {
    setReached([]); if (!src) return;
    const d = depths(src), t = Object.entries(d).map(([id, k]) => window.setTimeout(() => setReached((r) => [...r, id]), k * 550));
    return () => t.forEach(clearTimeout);
  }, [src, run]);
  const focus = hover ?? src;
  const fire = (id: string) => { setSrc(id); setRun((r) => r + 1); };
  const tip = NODES.find((n) => n.id === focus);
  return (
    <div className="pg">
      <div className="pg-head"><div><b>Try it: click a sensor to inject a fault</b><div className="muted small">Watch it travel along cause-and-effect edges. This is the idea Causyx applies to your real data.</div></div>
        <button className="btn sm" onClick={() => { setSrc(null); setRun((r) => r + 1); }} disabled={!src}><RotateCcw size={14} />Reset</button></div>
      <svg viewBox="0 0 660 310" className="pg-svg" role="group" aria-label="Interactive causal graph illustration">
        <defs><marker id="pgA" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 8 4 0 8z" fill="#BFA796" /></marker><marker id="pgB" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 8 4 0 8z" fill="#C8362E" /></marker></defs>
        {EDGES.map(([a, b]) => { const A = pos(a), B = pos(b), hit = dp[a] !== undefined && dp[b] !== undefined; const on = focus === a || focus === b;
          return <path key={a + b} d={`M${A.x + 44} ${A.y} C${A.x + 100} ${A.y} ${B.x - 100} ${B.y} ${B.x - 44} ${B.y}`} className={`pg-edge${hit ? " hit" : ""}${on ? " on" : ""}`} markerEnd={hit ? "url(#pgB)" : "url(#pgA)"} />; })}
        {NODES.map((n) => { const hit = reached.includes(n.id);
          return <g key={n.id} transform={`translate(${n.x - 44} ${n.y - 20})`} className={`pg-node${hit ? " hit" : ""}${src === n.id ? " src" : ""}`}
            tabIndex={0} role="button" aria-label={`${n.label}. Inject a fault here`} onClick={() => fire(n.id)} onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), fire(n.id))} onMouseEnter={() => setHover(n.id)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(n.id)} onBlur={() => setHover(null)}>
            <rect width="88" height="40" rx="12" /><text x="44" y="24" textAnchor="middle">{n.label}</text></g>; })}
      </svg>
      <div className="pg-foot">{tip ? <span><b>{tip.label}</b> · {tip.role}{src && dp[tip.id] !== undefined ? ` · reached after ${dp[tip.id]} step${dp[tip.id] === 1 ? "" : "s"}` : ""}</span> : <span className="muted">Hover or focus a node for details.</span>}
        {src && <span className="muted">Root cause: <b style={{ color: "var(--text)" }}>{pos(src).label}</b>, affecting {Object.keys(dp).length - 1} downstream variable{Object.keys(dp).length === 2 ? "" : "s"}</span>}</div>
    </div>
  );
}

export function BeforeAfter() {
  const [p, setP] = useState(55);
  const x = 40 + (p / 100) * 520;
  return (
    <div className="ba">
      <div className="pg-head"><div><b>Drag to compare: no action vs. intervention</b><div className="muted small">Illustrative curves. In the app these come from the simulator, with uncertainty bands.</div></div></div>
      <svg viewBox="0 0 600 240" className="pg-svg" role="img" aria-label="Illustrative before and after trajectories">
        <defs><clipPath id="baL"><rect x="0" y="0" width={x} height="240" /></clipPath><clipPath id="baR"><rect x={x} y="0" width={600 - x} height="240" /></clipPath><linearGradient id="baBand" x1="0" x2="0" y1="0" y2="1"><stop offset="0" style={{ stopColor: "var(--good)", stopOpacity: .25 }} /><stop offset="1" style={{ stopColor: "var(--good)", stopOpacity: 0 }} /></linearGradient></defs>
        {[50, 100, 150, 200].map((y) => <line key={y} x1="40" x2="570" y1={y} y2={y} stroke="#F1DDCF" />)}
        <line x1="40" x2="570" y1="70" y2="70" stroke="var(--warn)" strokeDasharray="4 5" /><text x="566" y="62" textAnchor="end" className="ax">safe limit</text>
        <g clipPath="url(#baL)"><path d="M40 190 C150 180 200 110 300 70 S470 30 570 22" className="ba-bad" /><path d="M40 190 C150 180 200 110 300 70 S470 30 570 22 V240 H40z" className="ba-wash" /></g>
        <g clipPath="url(#baR)"><path d="M40 190 C150 180 200 110 300 90 S470 130 570 150" className="ba-good" /><path d="M40 190 C150 180 200 110 300 90 S470 130 570 150 V240 H40z" fill="url(#baBand)" /></g>
        <line x1={x} x2={x} y1="14" y2="226" stroke="#2B1B13" strokeWidth="1.5" /><circle cx={x} cy="120" r="12" fill="#fff" stroke="#2B1B13" strokeWidth="1.5" /><text x={x} y="124" textAnchor="middle" fontSize="11" fontWeight="700">⇄</text>
        <text x="56" y="30" className="ba-lbl bad">Without action</text><text x="544" y="214" textAnchor="end" className="ba-lbl good">With intervention</text>
      </svg>
      <input className="ba-range" type="range" min={0} max={100} value={p} onChange={(e) => setP(+e.target.value)} aria-label="Compare before and after" />
    </div>
  );
}

const CAPS = [
  { i: Database, t: "Data ingest", c: "blue" }, { i: Activity, t: "Anomaly detection", c: "violet" }, { i: Network, t: "Causal discovery", c: "aqua" },
  { i: GitBranch, t: "Root cause", c: "blue" }, { i: FlaskConical, t: "Simulation", c: "violet" }, { i: Lightbulb, t: "Optimiser", c: "aqua" },
];
export function CapabilityMarks() {
  return <div className="caps" aria-label="Pipeline capabilities">{CAPS.map((c, k) => <div key={c.t} className={`cap ${c.c}`}><span className="cap-mark"><c.i size={22} strokeWidth={1.8} /></span><span>{c.t}</span>{k < CAPS.length - 1 && <i className="cap-arrow" aria-hidden>→</i>}</div>)}</div>;
}
