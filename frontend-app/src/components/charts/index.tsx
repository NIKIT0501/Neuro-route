import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { motion } from "framer-motion";
import "./charts.css";

export const PALETTE = { blue: "#E8743B", violet: "#C2551F", aqua: "#1F9D8B", ok: "#16A477", warn: "#E9A23B", bad: "#C8362E", ink: "#2B1B13", mute: "#8B6F5E", grid: "#F1DDCF" };

function useWidth<T extends HTMLElement>(): [React.RefObject<T | null>, number] {
  const ref = useRef<T | null>(null);
  const [w, setW] = useState(640);
  useEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver((e) => setW(Math.max(240, Math.floor(e[0].contentRect.width))));
    ro.observe(ref.current); return () => ro.disconnect();
  }, []);
  return [ref, w];
}

export function niceTicks(lo: number, hi: number, n = 5): number[] {
  if (!(hi > lo)) return [lo];
  const raw = (hi - lo) / n, mag = Math.pow(10, Math.floor(Math.log10(raw))), r = raw / mag;
  const step = (r < 1.5 ? 1 : r < 3 ? 2 : r < 7 ? 5 : 10) * mag;
  const out: number[] = []; for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-6; v += step) out.push(+v.toFixed(10));
  return out;
}
const f = (v: number) => Math.abs(v) >= 1000 ? v.toLocaleString(undefined, { maximumFractionDigits: 0 }) : +v.toFixed(Math.abs(v) < 10 ? 2 : 1) + "";

export interface Line { id: string; label: string; x: number[]; y: number[]; color: string; dashed?: boolean; width?: number; lo?: number[]; hi?: number[]; fill?: boolean }
export interface Marker { x: number; y: number; color: string; label?: string; r?: number }

/** Multi-line time-series chart with confidence bands, markers, a "now" rule and a hover crosshair. */
export function LineChart({ lines, markers = [], vline, height = 280, xLabel, yLabel, formatX, ariaLabel }: { lines: Line[]; markers?: Marker[]; vline?: { x: number; label: string }; height?: number; xLabel?: string; yLabel?: string; formatX?: (x: number) => string; ariaLabel: string }) {
  const [ref, W] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const m = { l: 52, r: 14, t: 12, b: xLabel ? 38 : 26 };
  const iw = W - m.l - m.r, ih = height - m.t - m.b;
  const dom = useMemo(() => {
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (const l of lines) { l.x.forEach((v) => { x0 = Math.min(x0, v); x1 = Math.max(x1, v); }); [l.y, l.lo ?? [], l.hi ?? []].forEach((a) => a.forEach((v) => { if (Number.isFinite(v)) { y0 = Math.min(y0, v); y1 = Math.max(y1, v); } })); }
    if (!Number.isFinite(x0)) return null;
    const pad = (y1 - y0) * 0.1 || 1; return { x0, x1: x1 === x0 ? x0 + 1 : x1, y0: y0 - pad, y1: y1 + pad };
  }, [lines]);
  if (!dom) return <div ref={ref} className="chart-empty muted small" style={{ height }}>No data to plot.</div>;
  const sx = (v: number) => m.l + ((v - dom.x0) / (dom.x1 - dom.x0)) * iw, sy = (v: number) => m.t + ih - ((v - dom.y0) / (dom.y1 - dom.y0)) * ih;
  const path = (xs: number[], ys: number[]) => xs.map((x, i) => `${i ? "L" : "M"}${sx(x).toFixed(1)},${sy(ys[i]).toFixed(1)}`).join("");
  const yt = niceTicks(dom.y0, dom.y1, 4), xt = niceTicks(dom.x0, dom.x1, Math.max(3, Math.floor(iw / 110)));
  const fx = formatX ?? ((v: number) => f(v));
  const nearest = (l: Line, x: number) => { let b = 0, d = Infinity; l.x.forEach((v, i) => { const dd = Math.abs(v - x); if (dd < d) { d = dd; b = i; } }); return b; };
  const hx = hover == null ? null : dom.x0 + ((hover - m.l) / iw) * (dom.x1 - dom.x0);

  return (
    <div ref={ref} className="chart" style={{ height }}>
      <svg width={W} height={height} role="img" aria-label={ariaLabel} onMouseMove={(e) => { const r = e.currentTarget.getBoundingClientRect(); const x = e.clientX - r.left; setHover(x >= m.l && x <= W - m.r ? x : null); }} onMouseLeave={() => setHover(null)}>
        {yt.map((t) => <g key={t}><line x1={m.l} x2={W - m.r} y1={sy(t)} y2={sy(t)} stroke={PALETTE.grid} /><text x={m.l - 8} y={sy(t) + 4} textAnchor="end" className="ax">{f(t)}</text></g>)}
        {xt.map((t) => <text key={t} x={sx(t)} y={height - m.b + 16} textAnchor="middle" className="ax">{fx(t)}</text>)}
        {xLabel && <text x={m.l + iw / 2} y={height - 4} textAnchor="middle" className="ax">{xLabel}</text>}
        {yLabel && <text transform={`translate(12 ${m.t + ih / 2}) rotate(-90)`} textAnchor="middle" className="ax">{yLabel}</text>}
        {vline && <g><line x1={sx(vline.x)} x2={sx(vline.x)} y1={m.t} y2={m.t + ih} stroke={PALETTE.mute} strokeDasharray="2 4" /><text x={sx(vline.x) + 5} y={m.t + 11} className="ax">{vline.label}</text></g>}
        {lines.map((l) => l.lo && l.hi && l.lo.length === l.x.length && (
          <motion.path key={l.id + "b"} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: .4, duration: .5 }} fill={l.color} fillOpacity={.14} stroke="none"
            d={l.x.map((x, i) => `${i ? "L" : "M"}${sx(x).toFixed(1)},${sy(l.hi![i]).toFixed(1)}`).join("") + l.x.slice().reverse().map((x, i, a) => `L${sx(x).toFixed(1)},${sy(l.lo![a.length - 1 - i]).toFixed(1)}`).join("") + "Z"} />
        ))}
        {lines.map((l) => <motion.path key={l.id} d={path(l.x, l.y)} fill="none" stroke={l.color} strokeWidth={l.width ?? 2} strokeDasharray={l.dashed ? "5 4" : undefined} strokeLinejoin="round" strokeLinecap="round" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: .9, ease: "easeOut" }} />)}
        {markers.map((k, i) => <circle key={i} cx={sx(k.x)} cy={sy(k.y)} r={k.r ?? 4.5} fill="#fff" stroke={k.color} strokeWidth={2}><title>{k.label}</title></circle>)}
        {hx != null && <g><line x1={hover!} x2={hover!} y1={m.t} y2={m.t + ih} stroke={PALETTE.mute} strokeOpacity={.5} />{lines.map((l) => { const i = nearest(l, hx); return <circle key={l.id} cx={sx(l.x[i])} cy={sy(l.y[i])} r={3.5} fill={l.color} stroke="#fff" strokeWidth={1.5} />; })}</g>}
      </svg>
      {hx != null && (
        <div className="chart-tip" style={{ left: Math.min(hover! + 12, W - 190), top: m.t }}>
          <div className="tiny muted">{fx(hx)}</div>
          {lines.map((l) => { const i = nearest(l, hx); return <div key={l.id} className="row tiny" style={{ gap: 6 }}><i className="sw" style={{ background: l.color }} />{l.label}<b className="num" style={{ marginLeft: "auto" }}>{f(l.y[i])}</b></div>; })}
        </div>
      )}
    </div>
  );
}

export function Legend({ items }: { items: { label: string; color: string; dashed?: boolean }[] }) {
  return <div className="legend">{items.map((i) => <span key={i.label} className="row" style={{ gap: 6 }}><i className="sw line" style={{ background: i.dashed ? "transparent" : i.color, borderTop: i.dashed ? `2px dashed ${i.color}` : undefined }} />{i.label}</span>)}</div>;
}

export function Sparkline({ values, color = PALETTE.blue, w = 84, h = 28 }: { values: number[]; color?: string; w?: number; h?: number }) {
  if (values.length < 2) return null;
  const lo = Math.min(...values), hi = Math.max(...values), r = hi - lo || 1;
  const d = values.map((v, i) => `${i ? "L" : "M"}${((i / (values.length - 1)) * (w - 2) + 1).toFixed(1)},${(h - 2 - ((v - lo) / r) * (h - 4)).toFixed(1)}`).join("");
  return <svg width={w} height={h} aria-hidden><motion.path d={d} fill="none" stroke={color} strokeWidth={1.8} strokeLinecap="round" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: .8 }} /></svg>;
}

export function Ring({ value, size = 96, stroke = 9, color = PALETTE.blue, children }: { value: number; size?: number; stroke?: number; color?: string; children?: ReactNode }) {
  const r = (size - stroke) / 2, c = 2 * Math.PI * r, v = Math.max(0, Math.min(1, value));
  return (
    <div className="ring" style={{ width: size, height: size }}>
      <svg width={size} height={size}><circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={PALETTE.grid} strokeWidth={stroke} />
        <motion.circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={stroke} strokeLinecap="round" strokeDasharray={c} initial={{ strokeDashoffset: c }} animate={{ strokeDashoffset: c * (1 - v) }} transition={{ duration: 1, ease: "easeOut" }} transform={`rotate(-90 ${size / 2} ${size / 2})`} /></svg>
      <div className="ring-in">{children}</div>
    </div>
  );
}

export function BarList({ items, max, color = PALETTE.blue }: { items: { label: string; value: number; color?: string; hint?: string }[]; max?: number; color?: string }) {
  const m = max ?? Math.max(1, ...items.map((i) => i.value));
  return (
    <div className="barlist">{items.map((i) => (
      <div key={i.label} className="bl"><span className="bl-name" title={i.label}>{i.label}</span>
        <div className="bar"><motion.i style={{ background: i.color ?? color, display: "block", height: "100%", borderRadius: 6 }} initial={{ width: 0 }} animate={{ width: `${(i.value / m) * 100}%` }} transition={{ duration: .7, ease: "easeOut" }} /></div>
        <span className="bl-val num">{i.hint ?? i.value}</span></div>
    ))}</div>
  );
}

/** Stacked columns over equal-width buckets (used for the anomaly timeline). */
export function Columns({ buckets, height = 150, colors, labels }: { buckets: { label: string; parts: number[] }[]; height?: number; colors: string[]; labels: string[] }) {
  const [ref, W] = useWidth<HTMLDivElement>();
  const max = Math.max(1, ...buckets.map((b) => b.parts.reduce((a, c) => a + c, 0)));
  const m = { l: 28, b: 22, t: 8 }, ih = height - m.b - m.t, slot = (W - m.l) / Math.max(1, buckets.length);
  return (
    <div ref={ref} className="chart" style={{ height }}>
      <svg width={W} height={height} role="img" aria-label="Anomaly counts over time">
        {niceTicks(0, max, 3).map((t) => <g key={t}><line x1={m.l} x2={W} y1={m.t + ih - (t / max) * ih} y2={m.t + ih - (t / max) * ih} stroke={PALETTE.grid} /><text x={m.l - 6} y={m.t + ih - (t / max) * ih + 4} textAnchor="end" className="ax">{t}</text></g>)}
        {buckets.map((b, i) => { let y = m.t + ih; return <g key={i}>{b.parts.map((p, k) => { const hgt = (p / max) * ih; y -= hgt; return hgt > 0 ? <motion.rect key={k} x={m.l + i * slot + slot * .18} width={slot * .64} rx={3} fill={colors[k]} initial={{ y: m.t + ih, height: 0 }} animate={{ y, height: hgt }} transition={{ duration: .6, delay: i * .02 }}><title>{`${b.label}: ${p} ${labels[k]}`}</title></motion.rect> : null; })}
          {(buckets.length <= 12 || i % Math.ceil(buckets.length / 8) === 0) && <text x={m.l + i * slot + slot / 2} y={height - 6} textAnchor="middle" className="ax">{b.label}</text>}</g>; })}
      </svg>
    </div>
  );
}
