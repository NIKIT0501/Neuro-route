import { h, pageHead, panel, stat, btn, badge, field, input, fmt, pct, fmtTs, fmtRange, title, table, pager, tabs, segmented, openModal, toast, withBusy, accordion, kv, list, errorBlock, loadingBlock, emptyState, mount, labelOf } from "../ui.js";
import { api, describeError } from "../api.js";
import { sel } from "../data.js";
import { rangeBar } from "../charts.js";

/** Render any JSON value readably without innerHTML: scalars as text, objects as key/value blocks. */
function deep(v, depth = 0) {
  if (v == null) return h("span", { class: "muted" }, "–");
  if (typeof v === "boolean") return badge(v ? "Yes" : "No", v ? "ok" : "sev-normal");
  if (typeof v === "number") return h("span", { class: "mono" }, fmt(v, 4));
  if (typeof v === "string") return v;
  if (Array.isArray(v)) {
    if (!v.length) return h("span", { class: "muted" }, "none");
    if (v.every((x) => typeof x !== "object")) return v.slice(0, 40).join(", ") + (v.length > 40 ? ` … (+${v.length - 40})` : "");
    return h("div", { class: "stack", style: { gap: "8px" } }, v.slice(0, 20).map((x) => h("div", { class: "inset" }, deep(x, depth + 1))));
  }
  const entries = Object.entries(v);
  if (depth >= 2) return h("span", { class: "mono small" }, JSON.stringify(v).slice(0, 160));
  return kv(Object.fromEntries(entries.map(([k, x]) => [title(k), deep(x, depth + 1)])));
}

export async function render(ctx) {
  const { items } = await api.get("/datasets");
  const head = pageHead("Monitor", "Data explorer", "Browse datasets, variables, statistics, raw rows and the data-quality report.",
    [btn("Upload CSV", { ico: "upload", onClick: () => openUpload(ctx) }), btn("Generate synthetic data", { variant: "primary", ico: "play", onClick: ctx.openGenerate })]);
  if (!items.length) return h("div", null, head, h("div", { class: "panel" }, h("div", { class: "panel-body" }, emptyState("No datasets yet", "Generate a synthetic plant or upload your own metrics CSV (a 'timestamp' column plus one column per sensor).", btn("Generate synthetic data", { variant: "primary", ico: "play", onClick: ctx.openGenerate })))));

  let viewId = items.some((d) => d.id === sel().datasetId) ? sel().datasetId : items[items.length - 1].id;
  let tab = "variables", source = "raw", offset = 0;
  const limit = 20;
  const side = h("div"), main = h("div");

  const drawList = () => {
    side.replaceChildren(h("div", { class: "panel flush" }, h("div", { class: "panel-head" }, h("h2", { class: "panel-title" }, "Datasets"), h("span", { class: "micro muted" }, String(items.length))),
      table({ columns: [{ key: "name", label: "Name", render: (d) => h("div", null, h("b", { style: { fontWeight: 500 } }, d.name), h("span", { class: "sub mono" }, d.id)) }, { key: "n_rows", label: "Rows", num: true, render: (d) => fmt(d.n_rows) }],
        rows: items.slice().reverse(), rowId: (d) => d.id, selectedId: viewId, onRow: (d) => { viewId = d.id; offset = 0; tab = "variables"; drawList(); drawMain(); } })));
  };

  async function drawMain() {
    mount(main, loadingBlock(6));
    try {
      const det = await api.cached(`/datasets/${viewId}`);
      const body = h("div");
      const header = h("div", { class: "panel" }, h("div", { class: "panel-body" }, h("div", { class: "row between", style: { marginBottom: "18px" } },
        h("div", null, h("h2", { class: "h3" }, det.name), h("div", { class: "mono micro muted" }, det.id)),
        h("div", { class: "row" }, badge(title(det.status), "ok"), badge(det.source, "plain"), det.has_ground_truth ? badge("Ground truth", "plain") : null)),
        h("div", { class: "stats" }, stat("Rows", fmt(det.n_rows), { big: false }), stat("Variables", fmt(det.n_variables), { big: false }), stat("Events", fmt(det.n_events), { big: false }),
          stat("Step", det.step_seconds ? `${fmt(det.step_seconds, 0)} s` : "–", { big: false }), stat("Span", det.start ? fmtRange(det.start, det.end) : "–", { big: false }))));
      const tabList = [{ id: "variables", label: "Variables" }, { id: "statistics", label: "Statistics" }, { id: "preview", label: "Rows" }, { id: "quality", label: "Data quality" }, ...(det.has_ground_truth ? [{ id: "truth", label: "Ground truth" }] : [])];
      const bar = tabs(tabList, tab, (t) => { tab = t; offset = 0; drawMain(); });
      mount(main, header, h("div", { style: { height: "var(--gap)" } }), bar, body);
      await drawTab(det, body);
    } catch (e) { mount(main, errorBlock(describeError(e), drawMain)); }
  }

  async function drawTab(det, body) {
    if (tab === "variables") {
      mount(body, h("div", { class: "panel flush" }, table({ columns: [
        { key: "name", label: "Variable", render: (v) => h("div", null, labelOf(v.name) === v.name ? v.name : labelOf(v.name), h("span", { class: "sub mono" }, v.name)) },
        { key: "role", label: "Role", render: (v) => badge(title(v.role), v.role === "controllable" ? "ok" : "sev-low") }, { key: "component", label: "Component", render: (v) => title(v.component) }, { key: "unit", label: "Unit" },
        { key: "min_value", label: "Min", num: true, render: (v) => fmt(v.min_value) }, { key: "nominal", label: "Nominal", num: true, render: (v) => fmt(v.nominal) }, { key: "max_value", label: "Max", num: true, render: (v) => fmt(v.max_value) },
        { key: "action_cost", label: "Action cost", num: true, render: (v) => (v.action_cost == null ? "–" : fmt(v.action_cost, 2)) }], rows: det.variables })));
    } else if (tab === "statistics") {
      const st = await api.cached(`/datasets/${viewId}/statistics`);
      mount(body, h("div", { class: "panel flush" }, table({ columns: [
        { key: "name", label: "Variable", render: (r) => h("div", null, r.name, r.stat.unit ? h("span", { class: "sub" }, r.stat.unit) : null) },
        { key: "count", label: "Count", num: true, render: (r) => fmt(r.stat.count) }, { key: "missing", label: "Missing", num: true, render: (r) => fmt(r.stat.missing) },
        { key: "mean", label: "Mean", num: true, render: (r) => fmt(r.stat.mean) }, { key: "std", label: "Std", num: true, render: (r) => fmt(r.stat.std) },
        { key: "dist", label: "Min · quartiles · max", render: (r) => rangeBar(r.stat, { w: 170 }) }, { key: "rng", label: "Range", num: true, render: (r) => `${fmt(r.stat.min)} – ${fmt(r.stat.max)}` }],
        rows: Object.entries(st.variables).map(([name, stat]) => ({ name, stat })) })));
    } else if (tab === "preview") {
      const pv = await api.get(`/datasets/${viewId}/preview`, { source, rows: limit, offset });
      const tools = h("div", { class: "toolbar" }, segmented([{ value: "raw", label: "Raw" }, { value: "processed", label: "Cleaned" }, { value: "events", label: "Events" }, { value: "labels", label: "Labels" }], source, (v) => { source = v; offset = 0; drawMain(); }),
        h("span", { class: "micro muted" }, source === "raw" ? "As ingested, before cleaning." : source === "processed" ? "After validation and cleaning." : source === "events" ? "Maintenance and operating events." : "Ground-truth fault labels (synthetic data only)."));
      const rows = pv.rows.map((r) => Object.fromEntries(pv.columns.map((c, i) => [c, r[i]])));
      const cols = pv.columns.map((c, i) => ({ key: c, label: c, num: i > 0 && typeof pv.rows[0]?.[i] === "number", render: (r) => (typeof r[c] === "number" ? fmt(r[c], 3) : r[c] == null ? h("span", { class: "muted" }, "–") : String(r[c])) }));
      mount(body, h("div", { class: "panel flush" }, tools, table({ columns: cols, rows, empty: "No rows in this source." }), pager({ offset, limit, total: pv.total_rows, onChange: (o) => { offset = o; drawMain(); } })));
    } else if (tab === "quality") {
      const st = await api.cached(`/datasets/${viewId}/statistics`);
      mount(body, h("div", { class: "panel" }, h("div", { class: "panel-body" }, deep(st.quality))));
    } else if (tab === "truth") {
      const gt = await api.cached(`/datasets/${viewId}/ground-truth`);
      mount(body, h("div", { class: "stack" },
        h("div", { class: "callout" }, "Ground truth exists only for synthetic data. It is used to score the methods and is never shown to them."),
        panel(`Known causal edges (${gt.edges.length})`, deep(gt.edges.slice(0, 40).map((e) => `${e.source ?? e.from} → ${e.target ?? e.to}${e.lag != null ? ` (lag ${e.lag})` : ""}`)), {}),
        panel(`Injected failure episodes (${gt.episodes.length})`, table({ columns: Object.keys(gt.episodes[0] || {}).slice(0, 7).map((k) => ({ key: k, label: title(k), render: (r) => (typeof r[k] === "object" ? JSON.stringify(r[k]) : String(r[k] ?? "–")) })), rows: gt.episodes }), { flush: true }),
        accordion("Simplifications in the simulation", list(gt.simplifications))));
    }
  }

  drawList(); drawMain();
  return h("div", null, head, h("div", { class: "grid" }, h("div", { class: "c-4 sticky-side" }, side), h("div", { class: "c-8" }, main)));
}

function openUpload(ctx) {
  const metrics = h("input", { type: "file", accept: ".csv,text/csv", class: "input", style: { padding: "5px" } });
  const events = h("input", { type: "file", accept: ".csv,text/csv", class: "input", style: { padding: "5px" } });
  const name = input({ placeholder: "Defaults to the file name" });
  const msg = h("div");
  const go = btn("Upload", { variant: "primary", ico: "upload", onClick: async () => {
    if (!metrics.files[0]) { mount(msg, errorBlock({ title: "Choose a metrics file", message: "The metrics CSV is required.", issues: [] })); return; }
    const form = new FormData(); form.append("metrics_file", metrics.files[0]); if (events.files[0]) form.append("events_file", events.files[0]); if (name.value.trim()) form.append("name", name.value.trim());
    try { const ds = await withBusy(go, () => api.upload("/datasets/upload", form)); m.close(); toast(`${ds.name} added (${fmt(ds.n_rows)} rows). Run an analysis from the run menu to use it.`, { title: "Uploaded" }); ctx.rerender(); }
    catch (e) { mount(msg, errorBlock(describeError(e))); }
  } });
  const m = openModal({ title: "Upload a dataset", body: h("div", { class: "stack" },
    h("p", { class: "muted" }, "A metrics CSV needs a 'timestamp' column and one numeric column per sensor. An events CSV is optional. Files are limited by the server's upload cap."),
    field("Metrics CSV (required)", metrics), field("Events CSV (optional)", events), field("Name", name), msg), footer: [btn("Cancel", { onClick: () => m.close() }), go] });
}
