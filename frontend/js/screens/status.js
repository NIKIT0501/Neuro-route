import { h, pageHead, panel, stat, btn, badge, input, fmt, fmtMs, title, table, mount, withBusy, errorBlock, loadingBlock, accordion, list, bar } from "../ui.js";
import { request, callLog, baseUrl, describeError } from "../api.js";
import { health, pollHealth, sel, hasRun } from "../data.js";
import { sparkline } from "../charts.js";
import { store } from "../store.js";

const pct = (arr, p) => { const a = arr.filter((x) => isFinite(x)).sort((x, y) => x - y); return a.length ? a[Math.min(a.length - 1, Math.floor((p / 100) * a.length))] : null; };
const origin = () => (store.get().apiBase || window.location.origin).replace(/\/+$/, "");

export async function render(ctx) {
  await pollHealth();
  const st = sel();
  const probeBox = h("div"), logBox = h("div"), specBox = h("div");

  const probes = () => {
    const ds = st.datasetId, run = st.causalRunId;
    const list = [["Health", "/health"], ["List datasets", "/datasets"]];
    if (ds) list.push(["Dataset detail", `/datasets/${ds}`], ["Row preview", `/datasets/${ds}/preview?rows=1`], ["Dataset statistics", `/datasets/${ds}/statistics`], ["List causal runs", `/datasets/${ds}/causal-runs`]);
    if (run) list.push(["Causal run", `/causal-runs/${run}`], ["Causal graph", `/causal-runs/${run}/graph`], ["Causal edges", `/causal-runs/${run}/edges?limit=1`], ["Root causes", `/causal-runs/${run}/root-causes`], ["Sensor diagnostics", `/causal-runs/${run}/sensor-diagnostics`], ["Run reliability", `/causal-runs/${run}/reliability`], ["Dashboard", `/causal-runs/${run}/dashboard`]);
    return list;
  };
  const runProbes = async () => {
    const res = [];
    for (const [name, path] of probes()) {
      const [p, q] = path.split("?"); const query = Object.fromEntries(new URLSearchParams(q || ""));
      const t0 = performance.now();
      try { await request("GET", p, { query }); res.push({ name, path, status: 200, ms: performance.now() - t0 }); }
      catch (e) { res.push({ name, path, status: e.status || 0, ms: performance.now() - t0, msg: e.message }); }
      drawProbes(res);
    }
    drawLog();
  };
  const probeBtn = btn("Run endpoint checks", { variant: "primary", ico: "play", onClick: () => withBusy(probeBtn, runProbes) });
  function drawProbes(res) {
    const max = Math.max(1, ...res.map((r) => r.ms));
    mount(probeBox, table({ columns: [{ key: "name", label: "Check", render: (r) => h("div", null, r.name, h("span", { class: "sub mono" }, r.path)) }, { key: "status", label: "Result", render: (r) => badge(r.status === 200 ? "OK" : r.status ? `HTTP ${r.status}` : "Unreachable", r.status === 200 ? "ok" : "sev-high") },
      { key: "bar", label: "", render: (r) => h("div", { style: { width: "140px" } }, bar(r.ms / max, "thin")) }, { key: "ms", label: "Time", num: true, render: (r) => fmtMs(r.ms) }], rows: res, empty: "Press 'Run endpoint checks' to time each read endpoint for the loaded run." }));
  }
  drawProbes([]);

  function drawLog() {
    const rows = callLog.slice().reverse().slice(0, 40), gets = callLog.filter((c) => c.method === "GET" && c.status === 200).map((c) => c.ms), errs = callLog.filter((c) => c.status >= 400 || c.status === 0).length;
    mount(logBox, h("div", { class: "stats", style: { padding: "var(--pad)", borderBottom: "1px solid var(--line)" } }, stat("Calls this session", fmt(callLog.length), { big: false }), stat("Errors", fmt(errs), { big: false }), stat("Median read", pct(gets, 50) == null ? "–" : fmtMs(pct(gets, 50)), { big: false }), stat("95th percentile read", pct(gets, 95) == null ? "–" : fmtMs(pct(gets, 95)), { big: false })),
      table({ columns: [{ key: "t", label: "Time", render: (c) => c.t.toTimeString().slice(0, 8) }, { key: "m", label: "Method", render: (c) => h("span", { class: "mono small" }, c.method) }, { key: "p", label: "Path", render: (c) => h("span", { class: "mono small" }, c.path) },
        { key: "s", label: "Status", render: (c) => badge(c.status ? String(c.status) : "—", c.status >= 200 && c.status < 300 ? "ok" : "sev-high") }, { key: "ms", label: "Time", num: true, render: (c) => fmtMs(c.ms) }], rows, empty: "No calls yet." }));
  }
  drawLog();

  // route catalogue from OpenAPI
  (async () => {
    try {
      const spec = await (await fetch(`${origin()}/openapi.json`)).json();
      const ops = Object.entries(spec.paths).flatMap(([path, m]) => Object.entries(m).map(([method, o]) => ({ method: method.toUpperCase(), path, tag: (o.tags || [""])[0], summary: o.summary || "" })));
      let q = ""; const body = h("div"), paint = () => mount(body, table({ columns: [{ key: "m", label: "Method", render: (o) => badge(o.method, o.method === "GET" ? "sev-low" : "ok") }, { key: "p", label: "Path", render: (o) => h("span", { class: "mono small" }, o.path) }, { key: "t", label: "Group", render: (o) => title(o.tag) }, { key: "s", label: "Summary", render: (o) => h("span", { class: "muted small" }, o.summary) }], rows: ops.filter((o) => !q || (o.path + o.summary + o.tag).toLowerCase().includes(q)) }));
      paint();
      mount(specBox, h("div", { class: "panel flush" }, h("div", { class: "panel-head" }, h("h2", { class: "panel-title" }, `API reference · ${ops.length} operations`), h("div", { style: { width: "220px" } }, input({ placeholder: "Filter routes", class: "input sm", "aria-label": "Filter routes", oninput: (e) => { q = e.target.value.toLowerCase(); paint(); } }))), body));
    } catch { mount(specBox, h("div", { class: "callout plain" }, "The OpenAPI document could not be loaded from this address.")); }
  })();

  const last = health.history.filter((x) => isFinite(x)).slice(-1)[0];
  return h("div", null,
    pageHead("System", "API and system status", `Talking to ${baseUrl()}`, [h("a", { class: "btn", href: `${origin()}/docs`, target: "_blank", rel: "noopener" }, "Interactive docs"), h("a", { class: "btn", href: `${origin()}/openapi.json`, target: "_blank", rel: "noopener" }, "OpenAPI JSON")]),
    h("div", { class: "grid" },
      h("div", { class: "c-4" }, panel("Service", h("div", null, h("div", { class: "row", style: { gap: "10px" } }, h("span", { class: `dot ${health.ok ? "on" : "off"}` }), h("span", { class: "h3" }, health.ok ? "Online" : "Offline")),
        health.info ? h("dl", { class: "kv", style: { marginTop: "16px" } }, h("dt", null, "Service"), h("dd", null, health.info.service), h("dt", null, "Version"), h("dd", { class: "mono" }, health.info.version), h("dt", null, "Round trip"), h("dd", { class: "mono" }, last != null ? fmtMs(last) : "–")) : h("p", { class: "muted", style: { marginTop: "12px" } }, "Start the server with: python run.py serve"),
        h("div", { style: { marginTop: "16px" } }, sparkline(health.history, { w: 240, h: 40 }))))),
      h("div", { class: "c-8" }, h("div", { class: "panel flush" }, h("div", { class: "panel-head" }, h("h2", { class: "panel-title" }, "Endpoint checks"), probeBtn), probeBox))),
    h("div", { class: "section panel flush" }, h("div", { class: "panel-head" }, h("h2", { class: "panel-title" }, "Requests made by this page"), btn("Refresh", { small: true, variant: "ghost", ico: "refresh", onClick: drawLog })), logBox),
    h("div", { class: "section" }, specBox));
}
