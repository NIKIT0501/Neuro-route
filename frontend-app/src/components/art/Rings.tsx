/* Original concentric-ring artwork for the landing and sign-in pages. Nodes slowly orbit; hover pauses them. */
const NODES = [
  { r: 130, a: 20, d: 38, s: 9 }, { r: 130, a: 200, d: 38, s: 7 },
  { r: 190, a: 120, d: 56, s: 10 }, { r: 190, a: 300, d: 56, s: 8 },
  { r: 250, a: 60, d: 80, s: 9 }, { r: 250, a: 240, d: 80, s: 11 },
];
export function RingsArt({ className }: { className?: string }) {
  const c = 300;
  return (
    <svg className={`rings ${className ?? ""}`} viewBox="0 0 600 600" aria-hidden>
      <defs>
        <linearGradient id="rg1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#FFE9D6" /><stop offset="1" stopColor="#F3A06A" /></linearGradient>
        <linearGradient id="rg2" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#FFD9BC" /><stop offset="1" stopColor="#EC8348" /></linearGradient>
        <linearGradient id="rg3" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#FFC79C" /><stop offset="1" stopColor="#E0612C" /></linearGradient>
        <radialGradient id="rg4" cx=".35" cy=".3"><stop offset="0" stopColor="#FFF3E8" /><stop offset="1" stopColor="#E8743B" /></radialGradient>
        <filter id="rsh" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="0" dy="8" stdDeviation="8" floodColor="#B8481A" floodOpacity=".25" /></filter>
      </defs>
      <circle cx={c} cy={c} r="285" fill="url(#rg1)" opacity=".55" />
      <circle cx={c} cy={c} r="235" fill="url(#rg2)" opacity=".7" />
      <circle cx={c} cy={c} r="175" fill="url(#rg3)" opacity=".8" />
      <circle cx={c} cy={c} r="115" fill="#FFF1E4" opacity=".92" />
      <circle cx={c} cy={c} r="70" fill="url(#rg4)" filter="url(#rsh)" />
      {[250, 190, 130].map((r) => <circle key={r} cx={c} cy={c} r={r} fill="none" stroke="#fff" strokeOpacity=".55" strokeDasharray="2 7" />)}
      {NODES.map((n, i) => (
        <g key={i} className="orbit" style={{ transformOrigin: `${c}px ${c}px`, animationDuration: `${n.d}s`, animationDirection: i % 2 ? "reverse" : "normal" }}>
          <g transform={`rotate(${n.a} ${c} ${c})`}><circle cx={c + n.r} cy={c} r={n.s + 5} fill="#fff" opacity=".9" filter="url(#rsh)" /><circle cx={c + n.r} cy={c} r={n.s} fill={i % 3 === 0 ? "#E8743B" : i % 3 === 1 ? "#F6A25B" : "#C2551F"} /></g>
        </g>
      ))}
    </svg>
  );
}
