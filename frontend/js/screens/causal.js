import { h, pageHead, panel, stat, btn, badge, field, select, toggle, fmt, pct, labelOf, title, table, segmented, pager, list, accordion, kv, errorBlock, loadingBlock, mount, plainCallout } from "../ui.js";
import { api, describeError } from "../api.js";
import { loadDashboard, loadGraph, sel } from "../data.js";
import { store } from "../store.js";
import { renderGraph, graphLegend, graphCounts } from "../graph.js";
import { guard, incidentSelect } from "./_shared.js";

export async function render(ctx) {
  const g = guard(ctx, "Causal intelligence"); if (g) return g;
  const run = sel().causalRunId;
  const d = await loadDashboard();
  const st0 = store.get();
  const f = { minConf: st0.graphMinConfidence || 0, status: "", contemp: true, onlyAnom: false, maxLag: "", edgeLabels: st0.graphEdgeLabels !== false, highlight: true };
  let selected = null, view = null, graph = null, edgeSort = "confidence", edgeOffset = 0;
  const graphBox = h("div"), inspector = h("div"), counts = h("span", { class: "micro muted" }), edgesBox = h("div"), pagerBox = h("div");

  const query = () => ({ min_confidence: f.minConf || undefined, status: f.status || undefined, include_contemporaneous: f.contemp, only_anomalous: f.onlyAnom || undefined, max_lag: f.maxLag === "" ? undefined : f.maxLag, incident_id: f.highlight ? d.overview.selected_incident_id || undefined : undefined });

  async function drawGraph() {
    mount(graphBox, h("div", { style: { height: "620px" } }, loadingBlock(4)));
    try {
      view = await loadGraph(query());
      counts.textContent = graphCounts(view);
      graph = renderGraph(view, { height: 620, orientation: "TB", edgeLabels: f.edgeLabels, selected, onNode: (n) => pick(n ? { type: "node", id: n.id } : null), onEdge: (e) => pick({ type: "edge", id: e.id, edge: e }) });
      mount(graphBox, graph.el);
    } catch (e) { mount(graphBox, errorBlock(describeError(e), drawGraph)); }
  }

  async function pick(s) {
    selected = s; graph && graph.select(s);
    if (!s) return drawInspectorHome();
    mount(inspector, loadingBlock(5));
    try {
      if (s.type === "node") {
        const r = await api.cached(`/causal-runs/${run}/variables/${encodeURIComponent(s.id)}`);
        const edgeRow = (e, other) => ({ other, lag: e.lag, sign: e.sign, conf: e.confidence, status: e.status, id: e.id });
        const rel = [...r.parents.map((e) => ({ ...edgeRow(e, e.source), dir: "cause" })), ...r.children.map((e) => ({ ...edgeRow(e, e.target), dir: "effect" })), ...r.undirected.map((e) => ({ ...edgeRow(e, e.source === s.id ? e.target : e.source), dir: "linked" }))];
        mount(inspector, h("div", { class: "stack" },
          h("div", null, h("div", { class: "eyebrow" }, "Variable"), h("h3", { class: "h3" }, r.node.label), h("div", { class: "mono micro muted" }, r.node.id)),
          kv({ Role: title(r.node.role), Component: title(r.node.component), Unit: r.node.unit || "–", Anomalies: fmt(r.anomaly.count || 0), "Worst severity": r.anomaly.max_severity ? title(String(r.anomaly.max_severity).toLowerCase()) : "None" }),
          rel.length ? h("div", null, h("div", { class: "plane-title" }, "Direct relations"), table({ columns: [
            { key: "dir", label: "", render: (x) => badge(x.dir, x.dir === "cause" ? "ok" : "sev-low") }, { key: "other", label: "Variable", render: (x) => labelOf(x.other) },
            { key: "lag", label: "Lag", num: true, render: (x) => `${x.sign} ${x.lag}` }, { key: "conf", label: "Conf.", num: true, render: (x) => pct(x.conf) }], rows: rel, rowId: (x) => x.id, onRow: (x) => pick({ type: "edge", id: x.id }) })) : h("p", { class: "muted" }, "No discovered relations for this variable."),
          r.ancestors.length ? h("div", null, h("div", { class: "plane-title" }, "Upstream chains"), list(r.ancestors.slice(0, 5).map((a) => `${a.path.map(labelOf).join(" → ")} · ${a.total_lag_steps} steps · ${pct(a.path_confidence)}`))) : null,
          r.descendants.length ? h("div", null, h("div", { class: "plane-title" }, "Downstream chains"), list(r.descendants.slice(0, 5).map((a) => `${a.path.map(labelOf).join(" → ")} · ${a.total_lag_steps} steps · ${pct(a.path_confidence)}`))) : null,
          r.root_cause_hypotheses.length ? plainCallout(h("b", null, "Involved in root-cause hypotheses: "), r.root_cause_hypotheses.map((x) => `${x.incident_id || ""} ${x.role || ""}`.trim()).join(", ") || "yes") : null,
          btn("Root-cause view", { small: true, ico: "root", onClick: () => ctx.navigate("rootcause") })));
      } else {
        const [src, tgt] = s.id.split("->");
        const ev = await api.cached(`/causal-runs/${run}/edges/${encodeURIComponent(src)}/${encodeURIComponent(tgt)}`);
        const e = ev.edge;
        mount(inspector, h("div", { class: "stack" },
          h("div", null, h("div", { class: "eyebrow" }, "Edge"), h("h3", { class: "h3" }, `${labelOf(e.source)} → ${labelOf(e.target)}`), h("div", { class: "row", style: { marginTop: "8px" } }, badge(e.status, e.status === "supported" ? "ok" : "sev-medium"), badge(`${e.sign === "-" ? "Negative" : "Positive"} effect`, "plain"), badge(e.contemporaneous ? "Same time" : `Lag ${e.lag}`, "plain"))),
          h("p", { class: "lead" }, ev.interpretation),
          kv({ Confidence: `${pct(e.confidence)} of resamples`, "Lag stability": pct(e.lag_confidence), Strength: fmt(e.strength, 3), "Partial correlation": fmt(e.partial_correlation, 3), "p-value": e.p_value < 0.001 ? "< 0.001" : fmt(e.p_value, 3) }),
          h("div", null, h("div", { class: "plane-title" }, "Evidence"), list(e.evidence)),
          ev.used_in_hypotheses && ev.used_in_hypotheses.length ? plainCallout(`Used in ${ev.used_in_hypotheses.length} root-cause hypothes${ev.used_in_hypotheses.length === 1 ? "is" : "es"}.`) : null,
          h("div", { class: "callout plain micro" }, e.causal_claim)));
      }
    } catch (e) { mount(inspector, errorBlock(describeError(e))); }
  }
  function drawInspectorHome() {
    mount(inspector, h("div", { class: "stack" },
      h("div", null, h("div", { class: "eyebrow" }, "Inspector"), h("p", { class: "muted" }, "Select a variable or an edge to see its causal evidence. Drag to pan, scroll to zoom, hover to focus a node's neighbourhood.")),
      h("div", null, h("div", { class: "plane-title" }, "Legend"), graphLegend()),
      plainCallout(h("b", null, "Read edges as hypotheses. "), "An arrow means the source helps predict the target one or more steps later, after accounting for other variables. It is evidence of a cause under stated assumptions, not proof.")));
  }

  async function drawEdges() {
    try {
      const r = await api.get(`/causal-runs/${run}/edges`, { sort: edgeSort, limit: 10, offset: edgeOffset, min_confidence: f.minConf || undefined, status: f.status || undefined, contemporaneous: f.contemp ? undefined : false });
      edgesBox.replaceChildren(table({ columns: [
        { key: "e", label: "Edge", render: (e) => h("div", null, `${labelOf(e.source)} → ${labelOf(e.target)}`, h("span", { class: "sub mono" }, e.id)) },
        { key: "lag", label: "Lag", num: true, render: (e) => `${e.sign} ${e.lag}` }, { key: "strength", label: "Strength", num: true, render: (e) => fmt(e.strength, 2) },
        { key: "confidence", label: "Confidence", num: true, render: (e) => pct(e.confidence) }, { key: "status", label: "Status", render: (e) => badge(e.status, e.status === "supported" ? "ok" : "sev-medium") }],
        rows: r.items, rowId: (e) => e.id, selectedId: selected && selected.id, onRow: (e) => pick({ type: "edge", id: e.id }) }));
      pagerBox.replaceChildren(pager({ offset: edgeOffset, limit: 10, total: r.total, onChange: (o) => { edgeOffset = o; drawEdges(); } }));
    } catch (e) { edgesBox.replaceChildren(errorBlock(describeError(e), drawEdges)); }
  }
  const refresh = () => { edgeOffset = 0; drawGraph(); drawEdges(); };
  const minConfVal = h("span", { class: "mono small" }, f.minConf.toFixed(2));
  const range = h("input", { class: "range", type: "range", min: 0, max: 1, step: 0.05, value: f.minConf, "aria-label": "Minimum confidence", oninput: (e) => { minConfVal.textContent = (+e.target.value).toFixed(2); }, onchange: (e) => { f.minConf = +e.target.value; store.set({ graphMinConfidence: f.minConf }); refresh(); } });

  const toolbar = h("div", { class: "toolbar" },
    h("div", { class: "field", style: { minWidth: "200px" } }, h("label", null, "Minimum confidence ", minConfVal), range),
    field("Status", select([{ value: "", label: "All edges" }, { value: "supported", label: "Supported only" }, { value: "tentative", label: "Tentative only" }], f.status, (v) => { f.status = v; refresh(); }, "sm")),
    field("Max lag (steps)", h("input", { class: "input sm", type: "number", min: 0, max: 50, placeholder: "any", style: { width: "90px" }, onchange: (e) => { f.maxLag = e.target.value === "" ? "" : Math.max(0, +e.target.value); refresh(); } })),
    h("div", { class: "row", style: { gap: "18px", paddingBottom: "4px" } },
      toggle("Same-time links", f.contemp, (v) => { f.contemp = v; refresh(); }), toggle("Only anomalous", f.onlyAnom, (v) => { f.onlyAnom = v; refresh(); }),
      toggle("Highlight root cause", f.highlight, (v) => { f.highlight = v; drawGraph(); }), toggle("Edge labels", f.edgeLabels, (v) => { f.edgeLabels = v; store.set({ graphEdgeLabels: v }); drawGraph(); })));

  drawGraph(); drawInspectorHome(); drawEdges();
  return h("div", null,
    pageHead("Analyse", "Causal intelligence", `Discovered lagged cause-and-effect structure for run ${run}. Causes sit at the top, effects below.`, [incidentSelect(d.overview.incidents, d.overview.selected_incident_id)]),
    h("div", { class: "panel flush" }, h("div", { class: "panel-head" }, h("h2", { class: "panel-title" }, "Causal graph"), counts), toolbar, h("div", { class: "grid", style: { gap: 0, alignItems: "stretch" } },
      h("div", { class: "c-8", style: { padding: "var(--pad)" } }, graphBox), h("div", { class: "c-4", style: { padding: "var(--pad)", borderLeft: "1px solid var(--line)" } }, inspector))),
    h("div", { class: "section panel flush" }, h("div", { class: "panel-head" }, h("h2", { class: "panel-title" }, "Edges"), segmented([{ value: "confidence", label: "Confidence" }, { value: "strength", label: "Strength" }, { value: "lag", label: "Lag" }], edgeSort, (v) => { edgeSort = v; edgeOffset = 0; drawEdges(); })), edgesBox, pagerBox));
}
