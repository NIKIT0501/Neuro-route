import { h, pageHead, panel, btn, badge, levelBadge, toggleChip, fmt, pct, labelOf, title, table, pager, mount, errorBlock, loadingBlock, withBusy, accordion, list, kv, bar, plainCallout, callout, emptyState, toast } from "../ui.js";
import { api, describeError } from "../api.js";
import { loadDashboard, sel } from "../data.js";
import { seriesChart, variablePicker, outcomeSummary, targetsTable, interventionCards, explanationBlock, warningsBlock, downstreamTable } from "./_outcome.js";
import { guard, incidentSelect } from "./_shared.js";

const STATUS = {
  optimal: ["Recommended action found", "The cheapest safe option that meets every target, under the model's assumptions."],
  no_intervention_needed: ["No action needed", "The targets are predicted to recover or stay within limits without any change."],
  partial: ["Best partial improvement", "No safe option fully meets the targets; this one gets closest. Treat it as a mitigation, not a fix."],
  infeasible: ["No safe action meets the targets", "Every candidate either breaks a safety limit or leaves the targets unmet."],
};

function flat(v, depth = 0) {
  if (v == null) return h("span", { class: "muted" }, "–");
  if (typeof v === "number") return fmt(v, 3);
  if (typeof v === "boolean") return v ? "Yes" : "No";
  if (typeof v === "string") return v;
  if (Array.isArray(v)) {
    if (v.length === 2 && v.every((x) => x == null || typeof x === "number")) return `${v[0] == null ? "no lower limit" : fmt(v[0])} to ${v[1] == null ? "no upper limit" : fmt(v[1])}`;
    if (v.every((x) => x == null || typeof x !== "object")) return v.map((x) => (x == null ? "–" : x)).join(", ") || "none";
    return h("div", { class: "stack", style: { gap: "6px" } }, v.map((x) => h("div", { class: "inset" }, flat(x, depth + 1))));
  }
  if (!Object.keys(v).length) return h("span", { class: "muted" }, "none");
  return kv(Object.fromEntries(Object.entries(v).map(([k, x]) => [title(k), flat(x, depth + 1)])));
}

const COMP_NAMES = { data_quality: "Data quality", anomaly_detection: "Anomaly detection", causal_structure: "Causal structure", root_cause: "Root-cause ranking", intervention_prediction: "Intervention prediction", optimization: "Optimization" };
function componentCard(name, c) {
  return h("div", { class: "inset" }, h("div", { class: "row between", style: { marginBottom: "10px" } }, h("b", { style: { fontWeight: 500 } }, COMP_NAMES[name] || title(name)), levelBadge(c.level)), bar(c.score, c.level === "high" ? "" : "steel"),
    h("div", { class: "micro muted", style: { margin: "8px 0" } }, c.covers),
    accordion(`Signals (${c.signals.length})`, h("div", { class: "stack", style: { gap: "8px" } }, c.signals.map((x) => h("div", { class: "small" }, h("div", { class: "row between", style: { flexWrap: "nowrap" } }, h("span", null, title(x.name)), h("span", { class: "mono muted" }, `${fmt(x.value, 2)} → ${fmt(x.score, 2)}`)), h("div", { class: "micro muted" }, x.basis))))));
}

export async function render(ctx) {
  const g = guard(ctx, "The optimization center"); if (g) return g;
  const d = await loadDashboard();
  const head = (tools) => pageHead("Act", "Optimization center", "Searches the allowed control moves for the cheapest safe action that brings the failing variables back, and shows every option it rejected and why.", tools);
  if (!d.what_if.available) return h("div", null, head([incidentSelect(d.overview.incidents, d.overview.selected_incident_id)]), h("div", { class: "panel" }, h("div", { class: "panel-body" }, emptyState("Optimization is not available for this incident", d.what_if.reason || "No failure incident with a usable control."))));

  const out = h("div");
  let candFilter = new Set(["selected", "feasible"]), candOffset = 0, candSort = "objective";
  const runBtn = btn("Run optimizer", { variant: "primary", ico: "play", onClick: () => go(true) });
  const top = [incidentSelect(d.overview.incidents, d.overview.selected_incident_id), runBtn];

  async function go(manual) {
    mount(out, h("div", { class: "panel" }, h("div", { class: "panel-body" }, h("p", { class: "muted", style: { marginBottom: "14px" } }, "Evaluating candidate actions… the first run takes a couple of seconds."), loadingBlock(5))));
    try {
      const work = async () => {
        const res = await api.post(`/causal-runs/${sel().causalRunId}/optimizations`, { incident_id: d.overview.selected_incident_id });
        const dd = await loadDashboard({ includeOptimization: true });
        return { res, rel: dd.optimization.recommendation_reliability };
      };
      const { res, rel } = manual ? await withBusy(runBtn, work) : await work();
      draw(res, rel);
    } catch (e) { mount(out, errorBlock(describeError(e), () => go(true))); }
  }

  function draw(res, rel) {
    const r = res.result, sel0 = r.selected, base = r.baseline, [headline, sub] = STATUS[r.status] || [title(r.status), ""];
    const ok = r.status === "optimal" || r.status === "no_intervention_needed";
    const banner = h("div", { class: "hero" }, h("div", { class: "eyebrow" }, `Optimizer · ${fmt(r.n_evaluated)} candidates evaluated`), h("h2", { style: { fontSize: "32px", fontWeight: 400, letterSpacing: "-0.03em" } }, headline), h("p", { class: "lead", style: { marginTop: "10px", maxWidth: "70ch" } }, sub),
      h("div", { class: "row", style: { marginTop: "14px" } }, badge(title(r.status.replace(/_/g, " ")), ok ? "ok" : "sev-medium"), rel ? h("span", { class: "row", style: { gap: "6px" } }, h("span", { class: "micro muted" }, "Recommendation confidence"), levelBadge(rel.overall)) : null));
    const blocks = [banner];
    if (sel0) {
      let v = (sel0.targets[0] || {}).variable || Object.keys(sel0.series)[0]; const chart = h("div"); const paint = () => mount(chart, seriesChart(sel0, base, v)); paint();
      blocks.push(h("div", { class: "panel" }, h("div", { class: "panel-body" }, outcomeSummary(sel0))),
        h("div", { class: "grid" }, h("div", { class: "c-5" }, panel("Recommended change", interventionCards(sel0))), h("div", { class: "c-7" }, panel("Predicted trajectory", chart, { tools: [variablePicker(sel0, v, (x) => { v = x; paint(); })] }))),
        panel("Targets", targetsTable(sel0), { flush: true }), r.status !== "no_intervention_needed" ? panel("Knock-on effects", downstreamTable(sel0), { flush: true }) : null);
    } else blocks.push(plainCallout(h("b", null, "Nothing selected. "), "See the rejected candidates below for the reasons."));
    if (r.infeasibility.length) blocks.push(panel("Why targets could not be fully met", flat(r.infeasibility)));

    // candidates
    const candBox = h("div"), candPager = h("div");
    const paintCands = () => {
      let rows = r.candidates.filter((c) => candFilter.has(c.status)).slice().sort((a, b) => (candSort === "cost" ? a.cost - b.cost : candSort === "risk" ? a.residual_risk - b.residual_risk : a.objective - b.objective));
      const total = rows.length; rows = rows.slice(candOffset, candOffset + 10);
      mount(candBox, table({ columns: [
        { key: "label", label: "Candidate", render: (c) => h("div", null, c.label, c.reasons.length ? h("span", { class: "sub" }, c.reasons.map((x) => x.message || x.reason || x.code || JSON.stringify(x)).slice(0, 2).join(" · ")) : null) },
        { key: "status", label: "Status", render: (c) => badge(title(c.status), c.status === "selected" ? "sev-critical" : c.status === "feasible" ? "ok" : "sev-low") },
        { key: "met", label: "Targets", render: (c) => badge(c.target_met ? "Met" : "Not met", c.target_met ? "ok" : "sev-medium") }, { key: "p", label: "Chance met", num: true, render: (c) => (c.target_probability == null ? "–" : pct(c.target_probability)) },
        { key: "cost", label: "Cost", num: true, render: (c) => fmt(c.cost, 1) }, { key: "dis", label: "Disruption", num: true, render: (c) => fmt(c.disruption, 2) }, { key: "risk", label: "Risk", num: true, render: (c) => fmt(c.residual_risk, 2) },
        { key: "obj", label: "Objective", num: true, render: (c) => fmt(c.objective, 2) }, { key: "safe", label: "Safe", render: (c) => (c.safe ? "Yes" : "No") }], rows, empty: "No candidates in this filter." }));
      mount(candPager, pager({ offset: candOffset, limit: 10, total, onChange: (o) => { candOffset = o; paintCands(); } }));
    };
    paintCands();
    const chips = h("div", { class: "row", style: { gap: "8px" } }, ["selected", "feasible", "rejected"].map((s) => toggleChip(title(s), candFilter.has(s), (on) => { on ? candFilter.add(s) : candFilter.delete(s); candOffset = 0; paintCands(); })));
    blocks.push(h("div", { class: "panel flush" }, h("div", { class: "panel-head" }, h("h2", { class: "panel-title" }, `Candidates (${fmt(r.candidates.length)} kept for review)`), chips), candBox, candPager));

    blocks.push(h("div", { class: "grid" },
      h("div", { class: "c-6" }, panel("Objective weights", flat(r.weights))), h("div", { class: "c-6" }, panel("Constraints", flat(r.constraints)))));
    if (rel) blocks.push(h("div", { class: "panel" }, h("div", { class: "panel-head" }, h("h2", { class: "panel-title" }, "How much to trust this recommendation"), levelBadge(rel.overall)),
      h("div", { class: "panel-body stack" }, h("p", { class: "lead" }, rel.causal_statement), h("div", { class: "grid" }, h("div", { class: "c-6" }, componentCard("intervention_prediction", rel.intervention_prediction)), h("div", { class: "c-6" }, componentCard("optimization", rel.optimization))),
        rel.backtest ? accordion("Back-test of the model on this plant's own history", flat(rel.backtest)) : null, rel.warnings.length ? accordion(`Warnings (${rel.warnings.length})`, list(rel.warnings)) : null)));
    blocks.push(h("div", { class: "panel" }, h("div", { class: "panel-body" }, h("div", { class: "plane-title" }, "Explanation"), explanationBlock(res.explanation), sel0 ? warningsBlock(sel0) : null, r.notes.length ? accordion("Optimizer notes", list(r.notes)) : null)));
    mount(out, h("div", { class: "stack" }, ...blocks.filter(Boolean)));
  }

  go(false);
  return h("div", null, head(top), out);
}
