// Dependency-free SVG charts drawn with the six reference colours.
import { h, s, fmt, fmtTs, tip } from "./ui.js";

const COLOR = { frost: "var(--fg-1)", steel: "var(--mark)", mist: "var(--mark-soft)", slate: "var(--fg-4)", indigo: "var(--accent)", accent: "var(--accent-text)" };
const col = (c) => COLOR[c] || c || COLOR.steel;

/** Wrap a draw(width) -> SVG function so the chart re-renders to fit its container. */
export function responsive(draw, fallbackW = 640) {
  const box = h("div", { style: { width: "100%", minWidth: 0 } });
  let lastW = 0, raf = 0;
  const paint = () => {
    const w = Math.floor(box.clientWidth) || fallbackW;
    if (Math.abs(w - lastW) < 2 && box.firstChild) return;
    lastW = w; box.replaceChildren(draw(Math.max(220, w)));
  };
  paint();
  if (typeof ResizeObserver !== "undefined") new ResizeObserver(() => { cancelAnimationFrame(raf); raf = requestAnimationFrame(paint); }).observe(box);
  return box;
}

export function niceTicks(min, max, n = 5) {
  if (!(isFinite(min) && isFinite(max))) return [0, 1];
  if (min === max) { const d = Math.abs(min) || 1; min -= d * 0.5; max += d * 0.5; }
  const span = max - min, raw = span / Math.max(1, n);
  const mag = 10 ** Math.floor(Math.log10(raw)), norm = raw / mag;
  const step = (norm < 1.5 ? 1 : norm < 3 ? 2 : norm < 7 ? 5 : 10) * mag;
  const out = []; for (let v = Math.ceil(min / step) * step; v <= max + step * 1e-6; v += step) out.push(+v.toPrecision(12));
  return out;
}

/**
 * Multi-series line chart with optional bands, vertical markers and a hover read-out.
 * series: [{ name, points:[[x,y]...], color, dash, width, band:{ lo:[[x,y]], hi:[[x,y]] } }]
 */
export function lineChart({ series, height = 260, xFmt = (v) => fmt(v, 0), yFmt = (v) => fmt(v, 2), markers = [], yTitle, xTitle, unit = "" }) {
  return responsive((W) => {
    const m = { l: 52, r: 14, t: 14, b: xTitle ? 38 : 26 }, iw = W - m.l - m.r, ih = height - m.t - m.b;
    const all = []; series.forEach((se) => { se.points.forEach((p) => all.push(p)); if (se.band) { se.band.lo.forEach((p) => all.push(p)); se.band.hi.forEach((p) => all.push(p)); } });
    const finite = all.filter((p) => isFinite(p[0]) && isFinite(p[1]));
    if (!finite.length) return h("div", { class: "muted small", style: { padding: "40px 0", textAlign: "center" } }, "No data to plot.");
    let x0 = Math.min(...finite.map((p) => p[0])), x1 = Math.max(...finite.map((p) => p[0]));
    let y0 = Math.min(...finite.map((p) => p[1])), y1 = Math.max(...finite.map((p) => p[1]));
    const pad = (y1 - y0) * 0.08 || Math.abs(y1) * 0.05 || 1; y0 -= pad; y1 += pad;
    const yt = niceTicks(y0, y1, Math.max(3, Math.floor(ih / 52))), xt = niceTicks(x0, x1, Math.max(3, Math.floor(iw / 110)));
    y0 = Math.min(y0, yt[0]); y1 = Math.max(y1, yt[yt.length - 1]);
    const X = (v) => m.l + ((v - x0) / (x1 - x0 || 1)) * iw, Y = (v) => m.t + (1 - (v - y0) / (y1 - y0 || 1)) * ih;
    const svg = s("svg", { class: "chart", viewBox: `0 0 ${W} ${height}`, width: W, height, role: "img" });
    yt.forEach((v) => svg.append(s("line", { class: "grid-line", x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v) }), s("text", { x: m.l - 8, y: Y(v) + 4, "text-anchor": "end" }, yFmt(v))));
    xt.forEach((v) => svg.append(s("line", { class: "axis-line", x1: X(v), x2: X(v), y1: m.t + ih, y2: m.t + ih + 4 }), s("text", { x: X(v), y: m.t + ih + 17, "text-anchor": "middle" }, xFmt(v))));
    svg.append(s("line", { class: "axis-line", x1: m.l, x2: W - m.r, y1: m.t + ih, y2: m.t + ih }));
    if (yTitle) svg.append(s("text", { x: 0, y: 10 }, yTitle));
    if (xTitle) svg.append(s("text", { x: m.l + iw / 2, y: height - 4, "text-anchor": "middle" }, xTitle));
    series.forEach((se) => {
      if (!se.band) return;
      const top = se.band.hi.map((p, i) => `${i ? "L" : "M"}${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join("");
      const bot = [...se.band.lo].reverse().map((p) => `L${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join("");
      svg.append(s("path", { d: `${top}${bot}Z`, style: { fill: col(se.color), opacity: 0.16, stroke: "none" } }));
    });
    markers.forEach((mk) => { if (mk.x < x0 || mk.x > x1) return; svg.append(s("line", { x1: X(mk.x), x2: X(mk.x), y1: m.t, y2: m.t + ih, style: { stroke: "var(--fg-3)", "stroke-dasharray": "2 4", "stroke-width": 1 } }), s("text", { x: X(mk.x) + 5, y: m.t + 10 }, mk.label)); });
    series.forEach((se) => {
      const pts = se.points.filter((p) => isFinite(p[0]) && isFinite(p[1]));
      if (!pts.length) return;
      svg.append(s("path", { d: pts.map((p, i) => `${i ? "L" : "M"}${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join(""), style: { fill: "none", stroke: col(se.color), "stroke-width": se.width || 1.6, "stroke-dasharray": se.dash || "none", "stroke-linejoin": "round" } }));
    });
    const cross = s("line", { y1: m.t, y2: m.t + ih, style: { stroke: "var(--fg-2)", "stroke-width": 1, opacity: 0 } });
    const dots = series.map((se) => s("circle", { r: 3.5, style: { fill: col(se.color), stroke: "var(--bg)", "stroke-width": 1.5, opacity: 0 } }));
    svg.append(cross, ...dots);
    const xs = [...new Set(finite.map((p) => p[0]))].sort((a, b) => a - b);
    const hit = s("rect", { class: "hit", x: m.l, y: m.t, width: iw, height: ih });
    hit.addEventListener("mousemove", (e) => {
      const r = svg.getBoundingClientRect(), px = ((e.clientX - r.left) / r.width) * W;
      const xv = x0 + ((px - m.l) / iw) * (x1 - x0);
      let lo = 0, hi = xs.length - 1; while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (xs[mid] < xv) lo = mid; else hi = mid; }
      const xn = Math.abs(xs[lo] - xv) <= Math.abs(xs[hi] - xv) ? xs[lo] : xs[hi];
      cross.setAttribute("x1", X(xn)); cross.setAttribute("x2", X(xn)); cross.style.opacity = 1;
      const rows = [];
      series.forEach((se, i) => {
        const p = se.points.find((q) => q[0] === xn);
        if (p && isFinite(p[1])) { dots[i].setAttribute("cx", X(xn)); dots[i].setAttribute("cy", Y(p[1])); dots[i].style.opacity = 1; rows.push(h("div", null, h("span", { class: "muted" }, `${se.name}  `), h("b", null, `${yFmt(p[1])}${unit ? " " + unit : ""}`))); }
        else dots[i].style.opacity = 0;
      });
      tip.show(e, [h("div", { class: "muted" }, `step ${xFmt(xn)}`), ...rows]);
    });
    hit.addEventListener("mouseleave", () => { cross.style.opacity = 0; dots.forEach((d) => (d.style.opacity = 0)); tip.hide(); });
    svg.append(hit);
    return svg;
  });
}

export function legend(items) {
  return h("div", { class: "chart-legend" }, items.map((i) => h("span", { style: { color: col(i.color) } }, h("i", { class: i.dash ? "dash" : i.box ? "box" : "" }), h("span", { style: { color: "var(--text-3)" } }, i.label))));
}

export function sparkline(values, { w = 120, h: hgt = 30, color = "accent" } = {}) {
  const v = (values || []).filter((x) => isFinite(x));
  const svg = s("svg", { class: "chart", viewBox: `0 0 ${w} ${hgt}`, width: w, height: hgt, "aria-hidden": "true" });
  if (v.length < 2) return svg;
  const lo = Math.min(...v), hi = Math.max(...v), X = (i) => (i / (v.length - 1)) * (w - 2) + 1, Y = (x) => hgt - 3 - ((x - lo) / (hi - lo || 1)) * (hgt - 6);
  svg.append(s("path", { d: v.map((x, i) => `${i ? "L" : "M"}${X(i).toFixed(1)},${Y(x).toFixed(1)}`).join(""), style: { fill: "none", stroke: col(color), "stroke-width": 1.5 } }));
  return svg;
}

export function ring(frac, { size = 72, stroke = 6, label } = {}) {
  const r = (size - stroke) / 2, c = 2 * Math.PI * r, f = Math.max(0, Math.min(1, frac || 0));
  const svg = s("svg", { viewBox: `0 0 ${size} ${size}`, width: size, height: size, role: "img", "aria-label": label || `${Math.round(f * 100)}%` },
    s("circle", { cx: size / 2, cy: size / 2, r, style: { fill: "none", stroke: "var(--surface-4)", "stroke-width": stroke } }),
    s("circle", { cx: size / 2, cy: size / 2, r, transform: `rotate(-90 ${size / 2} ${size / 2})`, style: { fill: "none", stroke: "var(--accent-text)", "stroke-width": stroke, "stroke-dasharray": `${c * f} ${c}`, "stroke-linecap": "butt" } }));
  return h("span", { class: "ring-wrap" }, svg, h("span", { class: "ring-num" }, label ?? `${Math.round(f * 100)}`));
}

const SEV_STYLE = {
  CRITICAL: { fill: "var(--accent)", stroke: "var(--accent-text)" },
  HIGH: { fill: "var(--accent-wash-2)", stroke: "var(--accent-text)" },
  MEDIUM: { fill: "transparent", stroke: "var(--fg-2)" },
  LOW: { fill: "transparent", stroke: "var(--fg-4)" },
};

/** Anomaly timeline: one row per variable, one bar per anomaly, styled by severity. */
export function timelineChart({ items, onPick }) {
  const rowsOrder = [...new Set(items.map((i) => i.row))];
  const rowH = 26;
  return responsive((W) => {
    const m = { l: 150, r: 14, t: 8, b: 26 }, iw = W - m.l - m.r, H = m.t + m.b + rowsOrder.length * rowH;
    if (!items.length) return h("div", { class: "muted small", style: { padding: "30px 0", textAlign: "center" } }, "No anomalies in range.");
    const t0 = Math.min(...items.map((i) => i.start)), t1 = Math.max(...items.map((i) => i.end)), X = (t) => m.l + ((t - t0) / (t1 - t0 || 1)) * iw;
    const svg = s("svg", { class: "chart", viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img", "aria-label": "Anomaly timeline" });
    rowsOrder.forEach((r, i) => { const y = m.t + i * rowH; svg.append(s("line", { class: "grid-line", x1: m.l, x2: W - m.r, y1: y + rowH, y2: y + rowH }), s("text", { x: m.l - 10, y: y + rowH / 2 + 4, "text-anchor": "end" }, r.length > 22 ? r.slice(0, 21) + "…" : r)); });
    niceTicks(t0, t1, Math.max(2, Math.floor(iw / 150))).forEach((t) => svg.append(s("text", { x: X(t), y: H - 8, "text-anchor": "middle" }, fmtTs(new Date(t).toISOString().slice(0, 16)))));
    items.forEach((it) => {
      const y = m.t + rowsOrder.indexOf(it.row) * rowH + 5, st = SEV_STYLE[it.sev] || SEV_STYLE.LOW;
      const rect = s("rect", { x: X(it.start), y, width: Math.max(3, X(it.end) - X(it.start)), height: rowH - 10, rx: 1, style: { fill: st.fill, stroke: st.stroke, "stroke-width": 1, cursor: "pointer" }, tabindex: 0, role: "button", "aria-label": it.label });
      rect.addEventListener("mousemove", (e) => tip.show(e, it.tip)); rect.addEventListener("mouseleave", tip.hide);
      rect.addEventListener("click", () => onPick && onPick(it)); rect.addEventListener("keydown", (e) => { if (e.key === "Enter") onPick && onPick(it); });
      svg.append(rect);
    });
    return svg;
  });
}

/** Vertical columns with value labels. items: [{label, value, accent}] */
export function columns({ items, height = 200, fmtVal = (v) => fmt(v, 2) }) {
  return responsive((W) => {
    const m = { l: 10, r: 10, t: 22, b: 40 }, iw = W - m.l - m.r, ih = height - m.t - m.b, n = items.length || 1, slot = iw / n, bw = Math.min(56, slot * 0.5);
    const mx = Math.max(1e-9, ...items.map((i) => Math.abs(i.value || 0)));
    const svg = s("svg", { class: "chart", viewBox: `0 0 ${W} ${height}`, width: W, height, role: "img" });
    svg.append(s("line", { class: "axis-line", x1: m.l, x2: W - m.r, y1: m.t + ih, y2: m.t + ih }));
    items.forEach((it, i) => {
      const hgt = (Math.abs(it.value || 0) / mx) * ih, x = m.l + i * slot + (slot - bw) / 2, y = m.t + ih - hgt;
      svg.append(s("rect", { x, y, width: bw, height: Math.max(1, hgt), style: { fill: it.accent ? "var(--accent)" : "var(--surface-4)", stroke: it.accent ? "var(--accent-text)" : "var(--fg-3)", "stroke-width": 1 } }),
        s("text", { x: x + bw / 2, y: y - 6, "text-anchor": "middle", style: { fill: "var(--text-1)" } }, fmtVal(it.value)),
        s("text", { x: x + bw / 2, y: m.t + ih + 15, "text-anchor": "middle" }, it.label.length > Math.floor(slot / 6.6) ? it.label.slice(0, Math.max(3, Math.floor(slot / 6.6) - 1)) + "…" : it.label));
      if (it.sub) svg.append(s("text", { x: x + bw / 2, y: m.t + ih + 29, "text-anchor": "middle", style: { fill: "var(--text-4)" } }, it.sub));
    });
    return svg;
  });
}

/** Tiny distribution glyph: min–max whisker, p25–p75 box, median tick. */
export function rangeBar({ min, p25, median, p75, max }, { w = 160, hgt = 18 } = {}) {
  const svg = s("svg", { viewBox: `0 0 ${w} ${hgt}`, width: w, height: hgt, "aria-hidden": "true", class: "chart" });
  if ([min, max].some((v) => v == null)) return svg;
  const X = (v) => 2 + ((v - min) / (max - min || 1)) * (w - 4);
  svg.append(s("line", { x1: X(min), x2: X(max), y1: hgt / 2, y2: hgt / 2, style: { stroke: "var(--fg-4)", "stroke-width": 1 } }),
    s("rect", { x: X(p25 ?? min), y: 4, width: Math.max(1, X(p75 ?? max) - X(p25 ?? min)), height: hgt - 8, style: { fill: "var(--accent-wash-2)", stroke: "var(--accent-text)", "stroke-width": 1 } }),
    s("line", { x1: X(median ?? min), x2: X(median ?? min), y1: 2, y2: hgt - 2, style: { stroke: "var(--fg-1)", "stroke-width": 1.5 } }));
  return svg;
}
