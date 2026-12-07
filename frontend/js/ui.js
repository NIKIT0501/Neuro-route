// DOM helpers and the shared component kit. Data is only ever inserted as text nodes (never innerHTML),
// so values coming from uploaded datasets cannot inject markup.

export function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  if (attrs && (typeof attrs !== "object" || attrs instanceof Node || Array.isArray(attrs))) { kids.unshift(attrs); attrs = null; }
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
    else if (k === "dataset") Object.assign(el.dataset, v);
    else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2).toLowerCase(), v);
    else if (["value", "checked", "disabled", "selected", "indeterminate"].includes(k)) el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  append(el, kids);
  return el;
}
function append(el, kids) {
  for (const k of kids.flat(Infinity)) {
    if (k == null || k === false) continue;
    el.append(k instanceof Node ? k : document.createTextNode(String(k)));
  }
}
const SVG_NS = "http://www.w3.org/2000/svg";
export function s(tag, attrs, ...kids) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") el.setAttribute("class", v);
    else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
    else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2).toLowerCase(), v);
    else el.setAttribute(k, v);
  }
  append(el, kids);
  return el;
}
export const clear = (el) => { while (el.firstChild) el.removeChild(el.firstChild); return el; };
export const mount = (el, ...kids) => { clear(el); append(el, kids); return el; };

// ---------- icons (static markup only) ----------
const ICON = {
  overview: "M3 3h7v9H3zM14 3h7v5h-7zM14 12h7v9h-7zM3 16h7v5H3z",
  monitor: "M3 12h4l3-8 4 16 3-8h4",
  database: "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6",
  alert: "M12 3 2 20h20zM12 10v4M12 17v.5",
  graph: "M6 6a2 2 0 1 0 0-.01M18 6a2 2 0 1 0 0-.01M12 18a2 2 0 1 0 0-.01M7.7 7.4l3 8.6M16.3 7.4l-3 8.6M8 6h8",
  root: "M12 3v6M12 9 6 14M12 9l6 5M6 14v3a2 2 0 1 0 .01 0M18 14v3a2 2 0 1 0 .01 0M12 3a1.5 1.5 0 1 0 .01 0",
  flask: "M9 3h6M10 3v6L4.5 19a1.5 1.5 0 0 0 1.3 2.2h12.4a1.5 1.5 0 0 0 1.3-2.2L14 9V3M7.5 15h9",
  compare: "M4 4h6v16H4zM14 9h6v11h-6zM17 4v2",
  target: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM12 12h.01",
  api: "M4 5h16v5H4zM4 14h16v5H4zM8 7.5h.01M8 16.5h.01",
  settings: "M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4",
  panel: "M4 4h16v16H4zM9 4v16",
  sun: "M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4",
  moon: "M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z",
  menu: "M4 7h16M4 12h16M4 17h16",
  search: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM20 20l-4-4",
  refresh: "M20 11a8 8 0 0 0-14.5-4M4 4v4h4M4 13a8 8 0 0 0 14.5 4M20 20v-4h-4",
  plus: "M12 5v14M5 12h14",
  close: "M6 6l12 12M18 6 6 18",
  upload: "M12 16V4M7 9l5-5 5 5M4 20h16",
  check: "M5 12.5l4.5 4.5L19 7",
  info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v6M12 7.5v.01",
  zin: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM20 20l-4-4M8 11h6M11 8v6",
  zout: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM20 20l-4-4M8 11h6",
  fit: "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5",
  play: "M7 4.5v15l12-7.5z",
  chevron: "M9 6l6 6-6 6",
  down: "M6 9l6 6 6-6",
  external: "M14 4h6v6M20 4l-9 9M18 14v6H4V6h6",
  trash: "M5 7h14M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3",
};
export function icon(name, size) {
  const svg = s("svg", { viewBox: "0 0 24 24", fill: "none", "stroke-width": "1.5", "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true", width: size, height: size });
  svg.append(s("path", { d: ICON[name] || ICON.info }));
  return svg;
}

// ---------- formatting ----------
export function fmt(n, d = 2) {
  if (n == null || Number.isNaN(n)) return "–";
  if (typeof n !== "number") return String(n);
  if (Number.isInteger(n) && Math.abs(n) < 1e9) return n.toLocaleString("en-US");
  const a = Math.abs(n);
  if (a !== 0 && (a < 0.001 || a >= 1e7)) return n.toExponential(1);
  return n.toLocaleString("en-US", { maximumFractionDigits: d, minimumFractionDigits: 0 });
}
export const pct = (x, d = 0) => (x == null ? "–" : `${(x * 100).toFixed(d)}%`);
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export function fmtTs(iso, withDate = true) {
  if (!iso) return "–";
  const m = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/.exec(iso);
  if (!m) return String(iso);
  const t = `${m[4]}:${m[5]}`;
  return withDate ? `${+m[3]} ${MONTHS[+m[2] - 1]}, ${t}` : t;
}
export function fmtRange(a, b) {
  if (!a || !b) return "–";
  return a.slice(0, 10) === b.slice(0, 10) ? `${fmtTs(a)} – ${fmtTs(b, false)}` : `${fmtTs(a)} – ${fmtTs(b)}`;
}
export function minutesBetween(a, b) { return Math.round((new Date(b) - new Date(a)) / 60000); }
export function fmtMs(ms) { return ms < 1 ? "<1 ms" : ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(1)} s`; }
export const title = (t) => String(t || "").replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());

// Variable labels learned from the graph (id -> human label)
export const labels = new Map();
export const labelOf = (id) => labels.get(id) || id;

// ---------- small components ----------
const SEV = { CRITICAL: 4, HIGH: 3, MEDIUM: 2, LOW: 1 };
export function sevBadge(sev) {
  if (!sev) return h("span", { class: "badge sev-normal" }, "Normal");
  const key = String(sev).toUpperCase(); const n = SEV[key] || 0;
  return h("span", { class: `badge sev-${key.toLowerCase()}`, title: `Severity: ${title(key.toLowerCase())}` },
    h("span", { class: "pips", "aria-hidden": "true" }, [1, 2, 3, 4].map((i) => h("i", { class: `pip${i <= n ? " on" : ""}` }))), title(key.toLowerCase()));
}
export function levelBadge(level) {
  const l = String(level || "insufficient").toLowerCase();
  return h("span", { class: `badge lvl-${l}` }, l === "insufficient" ? "Insufficient" : title(l));
}
export const badge = (text, cls = "") => h("span", { class: `badge ${cls}` }, text);
export const chipStatic = (t) => h("span", { class: "chip static" }, t);

export function btn(label, opts = {}) {
  const { variant = "", ico, onClick, small, disabled, title: ttl } = opts;
  return h("button", { class: `btn ${variant} ${small ? "sm" : ""}`.trim(), type: "button", onclick: onClick, disabled, title: ttl, "aria-label": opts.aria }, ico ? icon(ico) : null, label);
}
export const iconBtn = (ico, label, onClick) => h("button", { class: "icon-btn", type: "button", "aria-label": label, title: label, onclick: onClick }, icon(ico));

export function panel(titleText, body, { tools, cls = "", flush = false } = {}) {
  return h("section", { class: `panel ${flush ? "flush" : ""} ${cls}`.trim() },
    (titleText || tools) ? h("header", { class: "panel-head" }, h("h2", { class: "panel-title" }, titleText), tools ? h("div", { class: "row" }, tools) : null) : null,
    h("div", { class: "panel-body" }, body));
}
export function plane(titleText, ...body) { return h("section", { class: "plane" }, titleText ? h("h2", { class: "plane-title" }, titleText) : null, body); }
export function stat(label, value, { unit, foot, big = true } = {}) {
  return h("div", null, h("div", { class: "stat-label" }, label), h("div", { class: `num ${big ? "" : "sm"}` }, value, unit ? h("small", null, unit) : null), foot ? h("div", { class: "stat-foot" }, foot) : null);
}
export function pageHead(eyebrow, titleText, sub, tools) {
  return h("header", { class: "page-head" }, h("div", null, h("div", { class: "eyebrow" }, eyebrow), h("h1", { class: "page-title" }, titleText), sub ? h("p", { class: "page-sub" }, sub) : null), tools ? h("div", { class: "page-tools" }, tools) : null);
}
export function kv(obj) {
  const dl = h("dl", { class: "kv" });
  for (const [k, v] of Object.entries(obj)) if (v !== undefined) dl.append(h("dt", null, k), h("dd", null, v == null ? "–" : v));
  return dl;
}
export const list = (items) => h("ul", { class: "list" }, (items || []).map((i) => h("li", null, i)));
export const callout = (...c) => h("div", { class: "callout" }, c);
export const plainCallout = (...c) => h("div", { class: "callout plain" }, c);
export function accordion(summary, body, open = false) { return h("details", { class: "acc", open }, h("summary", null, summary), h("div", null, body)); }
export function bar(frac, cls = "") { return h("div", { class: `bar ${cls}`, role: "progressbar", "aria-valuenow": Math.round((frac || 0) * 100), "aria-valuemin": 0, "aria-valuemax": 100 }, h("i", { style: { width: `${Math.max(0, Math.min(1, frac || 0)) * 100}%` } })); }
export function barlist(items, { max, fmtVal = (v) => fmt(v, 0), cls = "" } = {}) {
  const m = max ?? Math.max(1, ...items.map((i) => i.value));
  return h("div", { class: "barlist" }, items.map((i) => h("div", { class: "bl" }, h("span", { class: "name", title: i.label }, i.label), bar(i.value / m, cls), h("span", { class: "val" }, fmtVal(i.value)))));
}

export function field(label, control, hint) { return h("div", { class: "field" }, h("label", null, label), control, hint ? h("span", { class: "micro muted" }, hint) : null); }
export function input(opts = {}) { return h("input", { class: "input", type: "text", ...opts }); }
export function select(options, value, onChange, cls = "") {
  const el = h("select", { class: `select ${cls}`, onchange: (e) => onChange && onChange(e.target.value) },
    options.map((o) => { const v = typeof o === "object" ? o.value : o; const l = typeof o === "object" ? o.label : o; return h("option", { value: v, selected: String(v) === String(value) }, l); }));
  return el;
}
export function segmented(options, value, onChange) {
  const wrap = h("div", { class: "seg", role: "group" });
  const draw = (v) => { wrap.innerHTML = ""; options.forEach((o) => wrap.append(h("button", { type: "button", "aria-pressed": String(o.value === v), onclick: () => { onChange(o.value); draw(o.value); } }, o.label))); };
  draw(value); return wrap;
}
export function toggleChip(label, pressed, onChange) {
  const b = h("button", { type: "button", class: "chip", "aria-pressed": String(!!pressed), onclick: () => { const v = b.getAttribute("aria-pressed") !== "true"; b.setAttribute("aria-pressed", String(v)); onChange(v); } }, label);
  return b;
}
export function toggle(label, checked, onChange) {
  return h("label", { class: "switch" }, h("input", { type: "checkbox", checked, onchange: (e) => onChange(e.target.checked) }), h("span", { class: "track" }), label);
}
export function tabs(items, active, onChange) {
  const wrap = h("div", { class: "tabs", role: "tablist" });
  items.forEach((t) => wrap.append(h("button", { class: "tab", role: "tab", "aria-selected": String(t.id === active), onclick: () => onChange(t.id) }, t.label)));
  return wrap;
}

export function table({ columns, rows, rowId, selectedId, onRow, empty = "No rows.", sort, onSort }) {
  const thead = h("tr", null, columns.map((c) => {
    const active = sort && sort.key === c.key;
    return h("th", { class: `${c.num ? "num-c" : ""} ${c.sortable ? "sortable" : ""}`, onclick: c.sortable && onSort ? () => onSort(c.key) : null, "aria-sort": active ? (sort.dir === "asc" ? "ascending" : "descending") : null },
      c.label, active ? (sort.dir === "asc" ? " ↑" : " ↓") : "");
  }));
  const body = rows.length ? rows.map((r, i) => {
    const id = rowId ? rowId(r) : i;
    return h("tr", { class: `${onRow ? "clickable" : ""} ${selectedId != null && id === selectedId ? "selected" : ""}`, tabindex: onRow ? 0 : null, onclick: onRow ? () => onRow(r) : null, onkeydown: onRow ? (e) => { if (e.key === "Enter") onRow(r); } : null },
      columns.map((c) => h("td", { class: `${c.num ? "num-c" : ""} ${c.cls || ""}` }, c.render ? c.render(r) : r[c.key])));
  }) : [h("tr", null, h("td", { colspan: columns.length, class: "muted", style: { height: "72px", textAlign: "center" } }, empty))];
  return h("div", { class: "table-wrap" }, h("table", { class: "t" }, h("thead", null, thead), h("tbody", null, body)));
}
export function pager({ offset, limit, total, onChange }) {
  const from = total ? offset + 1 : 0, to = Math.min(total, offset + limit);
  return h("div", { class: "pager" }, h("span", null, `${fmt(from)}–${fmt(to)} of ${fmt(total)}`),
    h("div", { class: "row" }, btn("Previous", { small: true, disabled: offset <= 0, onClick: () => onChange(Math.max(0, offset - limit)) }), btn("Next", { small: true, disabled: offset + limit >= total, onClick: () => onChange(offset + limit) })));
}

export function skeleton(w = "100%", hgt = "16px") { return h("div", { class: "skeleton", style: { width: w, height: hgt } }); }
export function loadingBlock(lines = 3) { return h("div", { class: "stack", style: { gap: "10px" }, "aria-busy": "true", "aria-label": "Loading" }, Array.from({ length: lines }, (_, i) => skeleton(`${90 - i * 14}%`, "14px"))); }
export function emptyState(titleText, text, ...actions) {
  return h("div", { class: "empty" }, h("h3", null, titleText), h("p", null, text), actions.length ? h("div", { class: "row", style: { justifyContent: "center" } }, actions) : null);
}
export function errorBlock(err, onRetry) {
  const d = (typeof err === "object" && err && "title" in err) ? err : { title: "Something went wrong", message: String(err), issues: [] };
  return h("div", { class: "callout" }, h("b", null, d.title), h("div", null, d.message),
    d.issues && d.issues.length ? h("ul", { class: "list", style: { marginTop: "8px" } }, d.issues.slice(0, 6).map((i) => h("li", null, `${i.location ? i.location + ": " : ""}${i.message}`))) : null,
    onRetry ? h("div", { style: { marginTop: "10px" } }, btn("Retry", { small: true, ico: "refresh", onClick: onRetry })) : null);
}

// ---------- overlays ----------
let toastHost;
export function toast(message, { title: t, error = false, ms = 5200 } = {}) {
  if (!toastHost) { toastHost = h("div", { class: "toasts", role: "status", "aria-live": "polite" }); document.body.append(toastHost); }
  const el = h("div", { class: `toast ${error ? "err" : ""}` }, t ? h("b", null, t) : null, message);
  toastHost.append(el); setTimeout(() => el.remove(), ms);
}
export function openModal({ title: t, body, footer, wide = false, onClose, cls = "" }) {
  const prev = document.activeElement;
  const closeFn = () => { document.removeEventListener("keydown", onKey, true); overlay.remove(); if (prev && prev.focus) prev.focus(); onClose && onClose(); };
  const onKey = (e) => { if (e.key === "Escape") { e.stopPropagation(); closeFn(); } };
  const modal = h("div", { class: `modal ${wide ? "wide" : ""} ${cls}`, role: "dialog", "aria-modal": "true", "aria-label": t },
    h("div", { class: "modal-head" }, h("h3", null, t), iconBtn("close", "Close", closeFn)),
    h("div", { class: "modal-body" }, body), footer ? h("div", { class: "modal-foot" }, footer) : null);
  const overlay = h("div", { class: "overlay", onmousedown: (e) => { if (e.target === overlay) closeFn(); } }, modal);
  document.body.append(overlay); document.addEventListener("keydown", onKey, true);
  const first = modal.querySelector("input, select, button.primary, button:not(.icon-btn)"); (first || modal).focus();
  return { close: closeFn, el: modal, overlay };
}
export function openDrawer({ title: t, body, onClose }) {
  const closeFn = () => { document.removeEventListener("keydown", onKey, true); wrap.remove(); onClose && onClose(); };
  const onKey = (e) => { if (e.key === "Escape") closeFn(); };
  const drawer = h("aside", { class: "drawer", role: "dialog", "aria-label": t }, h("div", { class: "modal-head" }, h("h3", null, t), iconBtn("close", "Close", closeFn)), h("div", { class: "modal-body" }, body));
  const wrap = h("div", null, h("div", { class: "overlay", style: { background: "var(--scrim)" }, onmousedown: closeFn }), drawer);
  document.body.append(wrap); document.addEventListener("keydown", onKey, true);
  return { close: closeFn };
}
export function confirmDialog(titleText, message, confirmLabel = "Confirm") {
  return new Promise((resolve) => {
    let done = false; const fin = (v) => { if (!done) { done = true; resolve(v); } };
    const m = openModal({ title: titleText, body: h("p", { class: "lead" }, message), onClose: () => fin(false),
      footer: [btn("Cancel", { onClick: () => m.close() }), btn(confirmLabel, { variant: "primary", onClick: () => { fin(true); m.close(); } })] });
  });
}
export function dropdown(anchor, items, onPick, { align = "left", width } = {}) {
  closeDropdown();
  const r = anchor.getBoundingClientRect();
  const menu = h("div", { class: "pop", role: "menu", style: { top: `${r.bottom + 6}px`, minWidth: `${width || Math.max(220, r.width)}px` } },
    items.map((it) => it.sep ? h("div", { class: "pop-sep" }) : h("button", { class: "pop-item", role: "menuitem", type: "button", "aria-current": it.current ? "true" : null, onclick: () => { closeDropdown(); onPick(it); } }, it.label, it.sub ? h("small", null, it.sub) : null)));
  if (align === "right") menu.style.right = `${Math.max(8, window.innerWidth - r.right)}px`; else menu.style.left = `${Math.min(r.left, window.innerWidth - 240)}px`;
  document.body.append(menu); dropdown.el = menu;
  setTimeout(() => { document.addEventListener("mousedown", outside, true); document.addEventListener("keydown", esc, true); });
  function outside(e) { if (!menu.contains(e.target) && !anchor.contains(e.target)) closeDropdown(); }
  function esc(e) { if (e.key === "Escape") closeDropdown(); }
  dropdown.cleanup = () => { document.removeEventListener("mousedown", outside, true); document.removeEventListener("keydown", esc, true); };
}
export function closeDropdown() { if (dropdown.el) { dropdown.el.remove(); dropdown.el = null; dropdown.cleanup && dropdown.cleanup(); } }

let tipEl;
export const tip = {
  show(evt, content) {
    if (!tipEl) { tipEl = h("div", { class: "tooltip", role: "tooltip" }); document.body.append(tipEl); }
    mount(tipEl, content); tipEl.style.display = "block";
    const w = tipEl.offsetWidth, hh = tipEl.offsetHeight;
    let x = evt.clientX + 14, y = evt.clientY + 14;
    if (x + w > window.innerWidth - 8) x = evt.clientX - w - 14;
    if (y + hh > window.innerHeight - 8) y = evt.clientY - hh - 14;
    tipEl.style.left = `${Math.max(8, x)}px`; tipEl.style.top = `${Math.max(8, y)}px`;
  },
  hide() { if (tipEl) tipEl.style.display = "none"; },
  attach(el, contentFn) { el.addEventListener("mousemove", (e) => tip.show(e, contentFn())); el.addEventListener("mouseleave", tip.hide); el.addEventListener("focus", () => { const r = el.getBoundingClientRect(); tip.show({ clientX: r.left, clientY: r.bottom }, contentFn()); }); el.addEventListener("blur", tip.hide); },
};

/** Run an async job on a button: spinner while pending, error toast on failure. */
export async function withBusy(button, fn) {
  button.classList.add("loading"); button.disabled = true;
  try { return await fn(); } finally { button.classList.remove("loading"); button.disabled = false; }
}
