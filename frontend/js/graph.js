// Interactive causal graph: layered layout (causes left, effects right), pan / zoom, hover focus, selection.
import { h, s, icon, tip, pct, title, fmt } from "./ui.js";

const NODE_W = 178, NODE_H = 46, MARGIN = 30;
const GAP = { LR: { layer: 232, node: 70 }, TB: { layer: 112, node: 206 } };

export function layout(view, orient = "LR") {
  const ids = view.nodes.map((n) => n.id), idx = new Map(ids.map((id, i) => [id, i]));
  const directed = view.edges.filter((e) => e.direction !== "undirected" && idx.has(e.source) && idx.has(e.target) && e.source !== e.target);
  const layer = Object.fromEntries(ids.map((id) => [id, 0]));
  for (let it = 0; it < ids.length; it++) {
    let changed = false;
    for (const e of directed) if (layer[e.target] < layer[e.source] + 1 && layer[e.source] + 1 < ids.length) { layer[e.target] = layer[e.source] + 1; changed = true; }
    if (!changed) break;
  }
  const connected = new Set(); view.edges.forEach((e) => { connected.add(e.source); connected.add(e.target); });
  const maxLayer = Math.max(0, ...Object.values(layer));
  const layers = Array.from({ length: maxLayer + 1 }, () => []);
  view.nodes.filter((n) => connected.has(n.id)).forEach((n) => layers[layer[n.id]].push(n.id));
  const isolated = view.nodes.filter((n) => !connected.has(n.id)).map((n) => n.id);
  if (isolated.length) { layers.push(isolated); isolated.forEach((id) => (layer[id] = layers.length - 1)); }
  const comp = Object.fromEntries(view.nodes.map((n) => [n.id, n.component]));
  layers.forEach((L) => L.sort((a, b) => (comp[a] || "").localeCompare(comp[b] || "") || a.localeCompare(b)));
  const pos = new Map(); const setPos = () => layers.forEach((L) => L.forEach((id, i) => pos.set(id, i)));
  setPos();
  const nbrs = (id) => view.edges.filter((e) => e.source === id || e.target === id).map((e) => (e.source === id ? e.target : e.source));
  for (let sweep = 0; sweep < 4; sweep++) {
    const order = sweep % 2 ? [...layers.keys()].reverse() : [...layers.keys()];
    for (const li of order) {
      const bary = (id) => { const ns = nbrs(id).filter((n) => layer[n] !== li); return ns.length ? ns.reduce((a, n) => a + pos.get(n), 0) / ns.length : pos.get(id); };
      layers[li].sort((a, b) => bary(a) - bary(b)); setPos();
    }
  }
  const rows = Math.max(1, ...layers.map((L) => L.length)), G = GAP[orient];
  const xy = new Map();
  layers.forEach((L, li) => L.forEach((id, i) => {
    const along = MARGIN + ((rows - L.length) / 2 + i) * G.node;
    xy.set(id, orient === "LR" ? { x: MARGIN + li * G.layer, y: along, layer: li } : { x: along, y: MARGIN + li * G.layer, layer: li });
  }));
  return orient === "LR"
    ? { xy, width: MARGIN * 2 + (layers.length - 1) * G.layer + NODE_W, height: MARGIN * 2 + (rows - 1) * G.node + NODE_H }
    : { xy, width: MARGIN * 2 + (rows - 1) * G.node + NODE_W, height: MARGIN * 2 + (layers.length - 1) * G.layer + NODE_H };
}

function edgeGeometry(e, a, b, orient) {
  let p0, p1, c1, c2;
  if (orient === "LR") {
    if (a.layer < b.layer) { p0 = [a.x + NODE_W, a.y + NODE_H / 2]; p1 = [b.x, b.y + NODE_H / 2]; const dx = Math.max(50, (p1[0] - p0[0]) * 0.5); c1 = [p0[0] + dx, p0[1]]; c2 = [p1[0] - dx, p1[1]]; }
    else if (a.layer === b.layer) { p0 = [a.x + NODE_W, a.y + NODE_H / 2]; p1 = [b.x + NODE_W, b.y + NODE_H / 2]; c1 = [p0[0] + 70, p0[1]]; c2 = [p1[0] + 70, p1[1]]; }
    else { p0 = [a.x, a.y + NODE_H / 2]; p1 = [b.x + NODE_W, b.y + NODE_H / 2]; c1 = [p0[0] - 70, p0[1]]; c2 = [p1[0] + 70, p1[1]]; }
  } else if (a.layer < b.layer) { p0 = [a.x + NODE_W / 2, a.y + NODE_H]; p1 = [b.x + NODE_W / 2, b.y]; const dy = Math.max(36, (p1[1] - p0[1]) * 0.5); c1 = [p0[0], p0[1] + dy]; c2 = [p1[0], p1[1] - dy]; }
  else if (a.layer === b.layer) { const right = b.x > a.x; p0 = [a.x + (right ? NODE_W : 0), a.y + NODE_H / 2]; p1 = [b.x + (right ? 0 : NODE_W), b.y + NODE_H / 2]; const dx = right ? 40 : -40; c1 = [p0[0] + dx, p0[1] - 30]; c2 = [p1[0] - dx, p1[1] - 30]; }
  else { p0 = [a.x + NODE_W / 2, a.y]; p1 = [b.x + NODE_W / 2, b.y + NODE_H]; c1 = [p0[0], p0[1] - 60]; c2 = [p1[0], p1[1] + 60]; }
  const mid = [(p0[0] + 3 * c1[0] + 3 * c2[0] + p1[0]) / 8, (p0[1] + 3 * c1[1] + 3 * c2[1] + p1[1]) / 8];
  return { p0, p1, c1, c2, mid };
}

export function nodeTip(n) {
  const a = n.anomaly || {};
  return [h("div", null, h("b", null, n.label)), h("div", { class: "muted mono" }, n.id),
    h("div", { class: "muted" }, `${title(n.role)} · ${title(n.component)}${n.unit ? " · " + n.unit : ""}`),
    h("div", null, a.count ? `${a.count} anomalies, worst ${title(String(a.max_severity || "").toLowerCase())}` : "No anomalies in this run"),
    n.root_cause ? h("div", null, `Hypothesised root cause · confidence ${pct(n.root_cause.confidence)}`) : null,
    n.downstream_impact ? h("div", null, "Downstream of the hypothesised root cause") : null,
    n.explained_effect ? h("div", { class: "muted" }, "Anomalous, but explained by its causes") : null];
}

/**
 * view: GraphView from the API. opts: { height, interactive, edgeLabels, onNode, onEdge, selected }
 * Returns { el, select({type,id}), fit() }.
 */
export function renderGraph(view, opts = {}) {
  const { height = 560, interactive = true, edgeLabels = true, onNode, onEdge, orientation = "LR" } = opts;
  const L = layout(view, orientation);
  const svg = s("svg", { class: "graph-svg", style: height ? { height: `${height}px` } : { aspectRatio: `${L.width} / ${L.height}` }, role: "img", "aria-label": "Causal graph" });
  const gEdges = s("g"), gNodes = s("g"), root = s("g");
  root.append(gEdges, gNodes); svg.append(root);
  const nodeEls = new Map(), edgeEls = new Map();
  let selected = opts.selected || null;

  for (const e of view.edges) {
    const a = L.xy.get(e.source), b = L.xy.get(e.target); if (!a || !b) continue;
    const g = edgeGeometry(e, a, b, orientation), dir = e.direction !== "undirected";
    const grp = s("g", { class: `g-edge ${e.style || ""} ${e.on_root_path ? "rootpath" : ""} hit` });
    grp.append(s("path", { d: `M${g.p0} C${g.c1} ${g.c2} ${g.p1}` }), s("path", { class: "hitbox", d: `M${g.p0} C${g.c1} ${g.c2} ${g.p1}` }));
    if (dir) {
      const dx = g.p1[0] - g.c2[0], dy = g.p1[1] - g.c2[1], len = Math.hypot(dx, dy) || 1, ux = dx / len, uy = dy / len, nx = -uy, ny = ux;
      const q = (k, w) => `${g.p1[0] - ux * k + nx * w},${g.p1[1] - uy * k + ny * w}`;
      grp.append(s("polygon", { class: "arrow", points: `${g.p1[0]},${g.p1[1]} ${q(10, 4.5)} ${q(10, -4.5)}` }));
    }
    if (edgeLabels) grp.append(s("text", { x: g.mid[0], y: g.mid[1] - 5, "text-anchor": "middle" }, `${e.sign || ""} lag ${e.lag}`));
    if (interactive) {
      grp.addEventListener("click", (ev) => { ev.stopPropagation(); onEdge && onEdge(e); });
      grp.addEventListener("mousemove", (ev) => tip.show(ev, [h("div", null, h("b", null, `${e.source} → ${e.target}`)), h("div", { class: "muted" }, `${e.sign === "-" ? "Negative" : "Positive"} · lag ${e.lag}${e.contemporaneous ? " (same time)" : ""} · confidence ${pct(e.confidence)} · ${e.status}`)]));
      grp.addEventListener("mouseleave", tip.hide);
    }
    edgeEls.set(e.id, { grp, e }); gEdges.append(grp);
  }

  for (const n of view.nodes) {
    const p = L.xy.get(n.id); if (!p) continue;
    const a = n.anomaly || {};
    const cls = ["g-node", n.exogenous ? "exo" : "", n.role === "controllable" ? "ctl" : "", a.count > 0 ? "anom" : "", n.root_cause ? "root" : "", n.downstream_impact ? "down" : "", n.explained_effect ? "expl" : ""].join(" ");
    const grp = s("g", { class: cls, transform: `translate(${p.x},${p.y})`, tabindex: interactive ? 0 : null, role: "button", "aria-label": n.label });
    grp.append(s("rect", { class: "ring", x: -3.5, y: -3.5, width: NODE_W + 7, height: NODE_H + 7, rx: 2 }), s("rect", { class: "body", width: NODE_W, height: NODE_H, rx: 2 }));
    if (n.role === "controllable") grp.append(s("rect", { class: "tick", x: 0, y: 0, width: 3, height: NODE_H }));
    const lab = n.label.length > 25 ? n.label.slice(0, 24) + "…" : n.label;
    const sub = n.root_cause ? `Root cause · ${pct(n.root_cause.confidence)}` : `${title(n.role)}${n.unit ? " · " + n.unit : ""}`;
    grp.append(s("text", { x: 12, y: 20 }, lab), s("text", { class: "sub", x: 12, y: 36 }, sub));
    if (interactive) {
      grp.addEventListener("click", (ev) => { ev.stopPropagation(); onNode && onNode(n); });
      grp.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); onNode && onNode(n); } });
      grp.addEventListener("mousemove", (ev) => tip.show(ev, nodeTip(n)));
      grp.addEventListener("mouseenter", () => focus(n.id));
      grp.addEventListener("mouseleave", () => { tip.hide(); focus(null); });
    }
    nodeEls.set(n.id, { grp, n }); gNodes.append(grp);
  }

  function focus(id) {
    const keep = new Set([id]);
    if (id) edgeEls.forEach(({ e }) => { if (e.source === id || e.target === id) { keep.add(e.source); keep.add(e.target); } });
    nodeEls.forEach(({ grp }, nid) => grp.classList.toggle("dim", !!id && !keep.has(nid)));
    edgeEls.forEach(({ grp, e }) => grp.classList.toggle("dim", !!id && e.source !== id && e.target !== id));
  }
  function select(sel) {
    selected = sel;
    nodeEls.forEach(({ grp }, id) => grp.classList.toggle("sel", !!sel && sel.type === "node" && sel.id === id));
    edgeEls.forEach(({ grp }, id) => grp.classList.toggle("sel", !!sel && sel.type === "edge" && sel.id === id));
  }
  select(selected);

  // viewport
  let vb = { x: 0, y: 0, w: L.width, h: L.height };
  const apply = () => svg.setAttribute("viewBox", `${vb.x} ${vb.y} ${vb.w} ${vb.h}`);
  const fit = () => { vb = { x: 0, y: 0, w: L.width, h: L.height }; apply(); };
  fit();
  const wrap = h("div", { class: "graph-wrap" }, svg);
  if (interactive) {
    const zoomBy = (k, cx = vb.x + vb.w / 2, cy = vb.y + vb.h / 2) => { const nw = Math.min(L.width * 3, Math.max(L.width / 6, vb.w * k)), r = nw / vb.w; vb = { x: cx - (cx - vb.x) * r, y: cy - (cy - vb.y) * r, w: nw, h: vb.h * r }; apply(); };
    const toSvg = (ev) => { const r = svg.getBoundingClientRect(), sc = Math.max(vb.w / r.width, vb.h / r.height); return { x: vb.x + (ev.clientX - r.left - (r.width - vb.w / sc) / 2) * sc, y: vb.y + (ev.clientY - r.top - (r.height - vb.h / sc) / 2) * sc, sc }; };
    svg.addEventListener("wheel", (ev) => { ev.preventDefault(); const p = toSvg(ev); zoomBy(ev.deltaY > 0 ? 1.12 : 1 / 1.12, p.x, p.y); }, { passive: false });
    let drag = null;
    svg.addEventListener("pointerdown", (ev) => { if (ev.target.closest(".g-node, .g-edge")) return; drag = { x: ev.clientX, y: ev.clientY, vb: { ...vb }, sc: toSvg(ev).sc }; svg.setPointerCapture(ev.pointerId); svg.classList.add("dragging"); });
    svg.addEventListener("pointermove", (ev) => { if (!drag) return; vb.x = drag.vb.x - (ev.clientX - drag.x) * drag.sc; vb.y = drag.vb.y - (ev.clientY - drag.y) * drag.sc; apply(); });
    const end = () => { drag = null; svg.classList.remove("dragging"); };
    svg.addEventListener("pointerup", end); svg.addEventListener("pointercancel", end);
    svg.addEventListener("click", () => { onNode && onNode(null); });
    const tools = h("div", { class: "graph-tools" },
      h("button", { class: "icon-btn", type: "button", "aria-label": "Zoom in", title: "Zoom in", onclick: () => zoomBy(1 / 1.25) }, icon("zin")),
      h("button", { class: "icon-btn", type: "button", "aria-label": "Zoom out", title: "Zoom out", onclick: () => zoomBy(1.25) }, icon("zout")),
      h("button", { class: "icon-btn", type: "button", "aria-label": "Fit to view", title: "Fit to view", onclick: fit }, icon("fit")));
    wrap.append(tools);
  }
  return { el: wrap, select, fit };
}

/** Legend drawn with the same glyphs as the graph. */
export function graphLegend() {
  const sample = (children) => s("svg", { viewBox: "0 0 26 12", width: 26, height: 12 }, ...children);
  const line = (style) => sample([s("path", { d: "M1 6H25", style: { stroke: "var(--fg-4)", "stroke-width": 1.5, ...style } })]);
  const box = (extra) => sample([s("rect", { x: 1, y: 1, width: 24, height: 10, rx: 1, style: { stroke: "var(--fg-4)", fill: "var(--surface-2)", "stroke-width": 1, ...extra } })]);
  const item = (svg, text) => h("span", null, svg, text);
  return h("div", { class: "legend" },
    item(line({}), "Supported edge"), item(line({ "stroke-dasharray": "5 3" }), "Tentative edge"), item(line({ "stroke-dasharray": "1.5 3.5", "stroke-linecap": "round" }), "Undirected (same time)"),
    item(box({ fill: "var(--accent)", stroke: "var(--accent-text)" }), "Hypothesised root cause"), item(box({ fill: "var(--accent-wash)", stroke: "var(--accent-text)" }), "Downstream of root"),
    item(box({ "stroke-dasharray": "2 2" }), "Exogenous input"), item(box({ stroke: "var(--fg-2)" }), "Anomalous"));
}
export const graphCounts = (v) => `${fmt(v.n_edges_shown)} of ${fmt(v.n_edges_total)} edges shown`;
