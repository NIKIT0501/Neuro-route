import { h, pageHead, panel, plane, stat, btn, sevBadge, levelBadge, badge, chipStatic, barlist, fmt, pct, fmtRange, fmtTs, minutesBetween, labelOf, title, list, accordion, errorBlock, toast, withBusy, table, bar } from "../ui.js";
import { loadDashboard } from "../data.js";
import { renderGraph } from "../graph.js";
import { ring } from "../charts.js";
import { store } from "../store.js";
import { describeError } from "../api.js";
import { guard, incidentSelect, kindLabel } from "./_shared.js";

const STAGES = {
  data_input: ["Data input", "data"], data_quality: ["Data quality", "monitor"], anomaly_detection: ["Anomaly detection", "anomalies"],
  causal_discovery: ["Causal discovery", "causal"], root_cause: ["Root cause", "rootcause"], confidence: ["Confidence", "rootcause"],
  what_if: ["What-if", "lab"], optimization: ["Optimization", "optimize"], recommendation: ["Recommendation", "optimize"],
};
const STATE = { done: "Done", available: "Ready", not_computed: "Not computed", unavailable: "Unavailable" };

export async function render(ctx) {
  const g = guard(ctx, "The overview"); if (g) return g;
  const d = await loadDashboard();
  const o = d.overview, stats = d.anomaly_monitoring.statistics;
  const inc = o.incidents.find((i) => i.id === o.selected_incident_id) || o.incidents[0];
  const hyp = d.explanation.root_cause_hypotheses[0];

  const head = pageHead("Monitor", "Plant overview", `Dataset ${o.dataset_id} · causal run ${o.run_id}`,
    [incidentSelect(o.incidents, o.selected_incident_id), btn("Open Causal Intelligence", { ico: "graph", onClick: () => ctx.navigate("causal") })]);

  // --- hero: the leading hypothesis for the selected incident
  const hero = inc ? h("div", { class: "hero" },
    h("div", { class: "eyebrow" }, `Leading hypothesis · ${inc.id}`),
    h("div", { class: "row", style: { alignItems: "flex-end", justifyContent: "space-between", gap: "28px" } },
      h("div", { class: "grow", style: { minWidth: "260px" } },
        h("h2", { style: { fontSize: "36px", fontWeight: 400, letterSpacing: "-0.03em", lineHeight: 1.1 } }, inc.top_root_candidate ? labelOf(inc.top_root_candidate) : "No root-cause candidate"),
        inc.top_root_candidate ? h("div", { class: "mono muted small", style: { marginTop: "6px" } }, inc.top_root_candidate) : null),
      inc.top_root_confidence != null ? h("div", { style: { textAlign: "right" } }, h("div", { class: "num" }, Math.round(inc.top_root_confidence * 100), h("small", null, "/100")), h("div", { class: "micro muted", style: { marginTop: "6px" } }, "ranking score, not a probability")) : null),
    h("p", { class: "lead", style: { margin: "18px 0 16px", maxWidth: "72ch" } }, d.explanation.causal_statement),
    h("div", { class: "row", style: { gap: "10px" } }, sevBadge(inc.max_severity), badge(kindLabel(inc.kind), "plain"), h("span", { class: "muted small" }, `${fmtRange(inc.start, inc.end)} · ${minutesBetween(inc.start, inc.end)} min`)),
    h("div", { class: "chips", style: { marginTop: "14px" } }, inc.anomalous_variables.map((v) => chipStatic(labelOf(v)))))
    : h("div", { class: "hero" }, h("div", { class: "eyebrow" }, "No incidents"), h("p", { class: "lead" }, "The detector found nothing to explain in this run."));

  const kpis = h("div", { class: "panel" }, h("div", { class: "panel-body" }, h("div", { class: "grid", style: { gap: "28px 20px" } },
    h("div", { class: "c-6" }, stat("Incidents", fmt(o.n_incidents), { foot: "grouped from anomalies" })),
    h("div", { class: "c-6" }, stat("Causal edges", fmt(o.n_edges), { foot: "lagged, directed" })),
    h("div", { class: "c-6" }, stat("Anomalies", fmt(stats.total), { foot: `${stats.by_method.length} detection methods` })),
    h("div", { class: "c-6" }, h("div", { class: "stat-label" }, "Run reliability"), h("div", { style: { marginTop: "6px" } }, levelBadge(o.reliability_overall)), h("div", { class: "stat-foot" }, `limited by ${title(o.reliability_limiting_component).toLowerCase()}`)))));

  // --- pipeline
  const pipe = h("div", { class: "pipeline" }, d.pipeline.map((st, i) => {
    const [name, target] = STAGES[st.stage] || [title(st.stage), "overview"];
    return h("button", { class: `stage ${st.status}`, type: "button", style: { background: "none", border: 0, textAlign: "left", color: "inherit", cursor: "pointer" }, title: st.detail, onclick: () => ctx.navigate(target) },
      h("div", { class: "stage-n" }, String(i + 1).padStart(2, "0")), h("div", { class: "stage-name" }, name), h("div", { class: "stage-state" }, STATE[st.status] || st.status));
  }));

  // --- graph + incidents
  const narrow = window.innerWidth < 760;
  const graph = renderGraph(d.causal_graph, { height: narrow ? 460 : null, interactive: false, edgeLabels: false, orientation: narrow ? "TB" : "LR" });
  graph.el.style.cursor = "pointer"; graph.el.addEventListener("click", () => ctx.navigate("causal"));
  const incTable = table({
    columns: [
      { key: "id", label: "Incident", render: (i) => h("div", null, h("b", { style: { fontWeight: 500 } }, i.id), h("span", { class: "sub" }, kindLabel(i.kind))) },
      { key: "sev", label: "Severity", render: (i) => sevBadge(i.max_severity) },
      { key: "root", label: "Top candidate", render: (i) => i.top_root_candidate ? h("div", null, labelOf(i.top_root_candidate), h("span", { class: "sub" }, `score ${i.top_root_confidence != null ? Math.round(i.top_root_confidence * 100) : "–"}`)) : h("span", { class: "muted" }, "none") },
    ],
    rows: o.incidents, rowId: (i) => i.id, selectedId: o.selected_incident_id, onRow: (i) => store.set({ incidentId: i.id }),
  });

  // --- anomalies
  const sevOrder = ["CRITICAL", "HIGH", "MEDIUM", "LOW"];
  const anomalyPanel = panel("Anomaly load", h("div", { class: "stack", style: { gap: "22px" } },
    h("div", null, h("div", { class: "label", style: { marginBottom: "10px" } }, "By severity"), barlist(sevOrder.map((k) => ({ label: title(k.toLowerCase()), value: stats.by_severity[k] || 0 })), { max: Math.max(1, ...Object.values(stats.by_severity)) })),
    h("div", null, h("div", { class: "label", style: { marginBottom: "10px" } }, "By variable"), barlist(Object.entries(stats.by_variable).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([k, v]) => ({ label: labelOf(k), value: v })), { cls: "steel" }))),
    { tools: [btn("All anomalies", { small: true, variant: "ghost", onClick: () => ctx.navigate("anomalies") })] });

  // --- recommendation
  const recBody = h("div");
  const drawRec = (opt) => {
    recBody.replaceChildren();
    if (!opt.computed) {
      const b = btn("Compute recommendation", { variant: "primary", ico: "play", onClick: async () => {
        try { await withBusy(b, async () => { const dd = await loadDashboard({ includeOptimization: true }); drawRec(dd.optimization); }); } catch (e) { toast(describeError(e).message, { error: true, title: "Optimization failed" }); }
      } });
      recBody.append(h("p", { class: "muted", style: { marginBottom: "14px" } }, "Not computed yet. The first run takes a couple of seconds."), b);
      return;
    }
    const rel = opt.recommendation_reliability;
    recBody.append(h("div", { class: "row", style: { gap: "20px", alignItems: "center" } },
      ring(opt.target_probability ?? 0, { size: 84, label: opt.target_probability != null ? String(Math.round(opt.target_probability * 100)) : "–" }),
      h("div", { class: "grow" }, h("div", { class: "row", style: { gap: "8px" } }, badge(title(String(opt.status).replace(/_/g, " ")), "ok"), rel ? h("span", { class: "row", style: { gap: "6px" } }, h("span", { class: "micro muted" }, "Confidence"), levelBadge(rel.overall)) : null),
        h("div", { class: "micro muted", style: { marginTop: "6px" } }, "chance the targets are met (model-estimated)"))));
    recBody.append(h("div", { class: "stack", style: { marginTop: "16px", gap: "10px" } }, (opt.selected_interventions || []).map((iv) => h("div", { class: "inset" },
      h("div", { class: "row between" }, h("b", { style: { fontWeight: 500 } }, labelOf(iv.variable)), h("span", { class: "muted small" }, `cost ${fmt(iv.cost, 1)}`)),
      h("div", { class: "mono", style: { marginTop: "6px", fontSize: "13px" } }, `${fmt(iv.current_value)} → `, h("span", { class: "accent" }, fmt(iv.proposed_value)), ` ${iv.unit || ""}`)))));
    if (!(opt.selected_interventions || []).length) recBody.append(h("p", { class: "muted", style: { marginTop: "12px" } }, opt.status === "no_intervention_needed" ? "No action needed for this incident." : "No intervention was selected."));
    recBody.append(h("div", { style: { marginTop: "14px" } }, btn("Open Optimization Center", { small: true, ico: "target", onClick: () => ctx.navigate("optimize") })));
  };
  drawRec(d.optimization);

  const limits = h("div", { class: "panel" }, h("div", { class: "panel-body" },
    accordion("What this analysis cannot tell you", list(d.explanation.limitations)),
    d.notes.length ? accordion("Notes on this response", list(d.notes)) : null));

  return h("div", null, head,
    h("div", { class: "grid" }, h("div", { class: "c-7" }, hero), h("div", { class: "c-5" }, kpis)),
    h("div", { class: "grid" }, h("div", { class: "c-12" }, panel("Analysis pipeline", pipe))),
    h("div", { class: "grid" }, h("div", { class: "c-12" }, panel("Causal graph", graph.el, { tools: [btn("Explore", { small: true, variant: "ghost", onClick: () => ctx.navigate("causal") })] }))),
    h("div", { class: "grid" }, h("div", { class: "c-4" }, panel("Incidents", incTable, { flush: true })), h("div", { class: "c-4" }, anomalyPanel), h("div", { class: "c-4" }, panel("Recommended action", recBody))),
    h("div", { class: "grid" }, h("div", { class: "c-12" }, limits)));
}
