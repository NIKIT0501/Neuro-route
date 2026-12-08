import { useId, type ComponentType, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { ArrowUpRight } from "lucide-react";
import "./glow.css";

/* Glowing bento artwork in the light theme: soft orange light, thin glowing lines, a lit core. All original. */
export type GlowKind = "rings" | "steps" | "chart" | "network";

export function GlowArt({ kind, icon: Icon }: { kind: GlowKind; icon?: ComponentType<{ size?: number; strokeWidth?: number }> }) {
  const id = useId().replace(/:/g, "");
  const defs = (
    <defs>
      <linearGradient id={`${id}l`} x1="0" x2="1"><stop offset="0" stopColor="#F6A25B" stopOpacity="0" /><stop offset=".5" stopColor="#E8743B" /><stop offset="1" stopColor="#F6A25B" stopOpacity="0" /></linearGradient>
      <linearGradient id={`${id}a`} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#E8743B" stopOpacity=".35" /><stop offset="1" stopColor="#E8743B" stopOpacity="0" /></linearGradient>
      <radialGradient id={`${id}c`} cx=".4" cy=".3"><stop offset="0" stopColor="#FFF3E8" /><stop offset="1" stopColor="#E8743B" /></radialGradient>
      <filter id={`${id}g`} x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="5" /></filter>
    </defs>
  );
  return (
    <div className="glow-art" aria-hidden>
      <svg viewBox="0 0 320 150" preserveAspectRatio="xMidYMid slice">
        {defs}
        {kind === "rings" && <g>
          <ellipse cx="160" cy="118" rx="150" ry="34" fill="none" stroke={`url(#${id}l)`} strokeWidth="1.4" /><ellipse cx="160" cy="118" rx="110" ry="24" fill="none" stroke={`url(#${id}l)`} strokeWidth="1.4" /><ellipse cx="160" cy="118" rx="70" ry="15" fill="none" stroke={`url(#${id}l)`} strokeWidth="1.6" />
          <circle cx="160" cy="78" r="34" fill="#E8743B" opacity=".35" filter={`url(#${id}g)`} /><circle cx="160" cy="78" r="30" fill="#fff" stroke="#F6C9A6" strokeWidth="1.5" /><circle cx="160" cy="78" r="23" fill={`url(#${id}c)`} />
        </g>}
        {kind === "steps" && <g>
          <circle cx="160" cy="46" r="26" fill="#E8743B" opacity=".4" filter={`url(#${id}g)`} />
          {[0, 1, 2, 3].map((i) => <rect key={i} x={70 + i * 14} y={128 - i * 22} width={180 - i * 28} height="20" rx="6" fill="#fff" stroke="#F3C9A8" strokeWidth="1.3" opacity={1 - i * .08} />)}
          <rect x="112" y="40" width="96" height="18" rx="6" fill={`url(#${id}c)`} />
        </g>}
        {kind === "chart" && <g>
          {[40, 75, 110].map((y) => <line key={y} x1="20" x2="300" y1={y} y2={y} stroke="#F1DDCF" strokeDasharray="3 5" />)}
          <path d="M20 128 C70 120 100 118 130 96 S190 70 215 52 S270 30 300 20 V150 H20Z" fill={`url(#${id}a)`} />
          <path d="M20 128 C70 120 100 118 130 96 S190 70 215 52 S270 30 300 20" fill="none" stroke="#E8743B" strokeWidth="2.4" strokeLinecap="round" />
          <circle cx="215" cy="52" r="14" fill="#E8743B" opacity=".35" filter={`url(#${id}g)`} /><circle cx="215" cy="52" r="5.5" fill="#fff" stroke="#E8743B" strokeWidth="2.4" />
        </g>}
        {kind === "network" && <g>
          <path d="M70 100 C110 40 210 40 250 100" fill="none" stroke={`url(#${id}l)`} strokeWidth="1.6" /><path d="M70 100 C120 120 200 120 250 100" fill="none" stroke={`url(#${id}l)`} strokeWidth="1.6" />
          <circle cx="160" cy="62" r="22" fill="#E8743B" opacity=".4" filter={`url(#${id}g)`} />
          {[[70, 100], [250, 100], [160, 62]].map(([x, y], i) => <g key={i}><circle cx={x} cy={y} r="17" fill="#fff" stroke="#F3C9A8" strokeWidth="1.5" /><circle cx={x} cy={y} r="8" fill={i === 2 ? `url(#${id}c)` : "#F6A25B"} /></g>)}
        </g>}
      </svg>
      {Icon && kind !== "chart" && kind !== "network" && <span className="glow-core"><Icon size={22} strokeWidth={1.8} /></span>}
    </div>
  );
}

export function GlowTile({ kind, icon, title, text, to, className, children }: { kind: GlowKind; icon?: ComponentType<{ size?: number; strokeWidth?: number }>; title: string; text?: string; to?: string; className?: string; children?: ReactNode }) {
  const body = (<>
    <div className="gt-head"><h3>{title}</h3>{to && <span className="gt-go"><ArrowUpRight size={16} /></span>}</div>
    {text && <p>{text}</p>}
    <GlowArt kind={kind} icon={icon} />
    {children}
  </>);
  return to ? <Link to={to} className={`gt ${className ?? ""}`}>{body}</Link> : <div className={`gt ${className ?? ""}`}>{body}</div>;
}
