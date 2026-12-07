import { h, pageHead, panel, btn, badge, levelBadge, field, select, input, toggle, toggleChip, fmt, pct, labelOf, title, table, mount, errorBlock, withBusy, emptyState, accordion, list, plainCallout, iconBtn } from "../ui.js";
import { api, describeError } from "../api.js";
import { loadDashboard, sel } from "../data.js";
import { columns } from "../charts.js";
import { lineChart, legend } from "../charts.js";
import { explanationBlock } from "./_outcome.js";
import { guard, incidentSelect } from "./_shared.js";

const KIND = { baseline: "Do nothing", scenario: "Your scenario", combined: "All combined", optimized: "Optimizer pick" };
const dn = (r) => (r.kind === "baseline" ? "Do nothing" : r.kind === "optimized" ? "Optimizer pick" : r.kind === "combined" ? "All combined" : r.name);
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

export async function render(ctx) {
  const g = guard(ctx, "Scenario comparison"); if (g) return g;
  const d = await loadDashboard(); const wi = d.what_if;
  const head = pageHead("Act", "Scenario comparison", "Put several candidate actions side by side against doing nothing, ranked by one transparent objective.", [incidentSelect(d.overview.incidents, d.overview.selected_incident_id)]);
  if (!wi.available) return h("div", null, head, h("div", { class: "panel" }, h("div", { class: "panel-body" }, emptyState("Comparison is not available for this incident", wi.reason || "No failure incident with a usable control."))));

  const ctl = wi.controllable;
  const saved = (await api.get(`/causal-runs/${sel().causalRunId}/scenarios`)).items;
  const mk = (i) => { const c = ctl[i % ctl.length], span = c.max - c.min; return { name: `Option ${String.fromCharCode(65 + i)}`, variable: c.variable, value: +clamp(i % 2 ? c.current_value - span * 0.2 : c.current_value + span * 0.25, c.min, c.max).toFixed(2) }; };
  let slots = [mk(0), mk(1)], savedPick = new Set(), includeCombined = true, includeOptimized = true;
  const form = h("div", { class: "stack" }), resultBox = h("div");

  const slotView = (sl, i) => {
    const c = ctl.find((x) => x.variable === sl.variable);
    return h("div", { class: "inset stack", style: { gap: "10px" } },
      h("div", { class: "row between", style: { flexWrap: "nowrap" } }, h("div", { class: "grow" }, input({ value: sl.name, class: "input sm", maxlength: 60, "aria-label": "Scenario name", oninput: (e) => { sl.name = e.target.value; } })), slots.length > 1 ? iconBtn("trash", "Remove scenario", () => { slots.splice(i, 1); draw(); }) : null),
      h("div", { class: "grid", style: { gap: "10px" } }, h("div", { class: "c-7" }, select(ctl.map((x) => ({ value: x.variable, label: labelOf(x.variable) })), sl.variable, (v) => { sl.variable = v; sl.value = ctl.find((x) => x.variable === v).current_value; draw(); }, "sm")),
        h("div", { class: "c-5" }, h("input", { class: "input sm", type: "number", step: "any", value: sl.value, "aria-label": "Set to", oninput: (e) => { sl.value = e.target.value === "" ? null : +e.target.value; } }))),
      h("div", { class: "micro muted" }, `Set to a value between ${fmt(c.min)} and ${fmt(c.max)} (now ${fmt(c.current_value)})`));
  };
  function draw() {
    mount(form, ...slots.map(slotView), slots.length + savedPick.size < 5 ? btn("Add scenario", { small: true, ico: "plus", onClick: () => { slots.push(mk(slots.length)); draw(); } }) : null,
      saved.length ? h("div", null, h("div", { class: "plane-title" }, "Include saved scenarios"), h("div", { class: "chips" }, saved.map((s) => toggleChip(s.name, savedPick.has(s.scenario_id), (on) => { on ? savedPick.add(s.scenario_id) : savedPick.delete(s.scenario_id); })))) : null,
      h("div", { class: "stack", style: { gap: "10px" } }, toggle("Also try all of these together", includeCombined, (v) => { includeCombined = v; }), toggle("Also add the optimizer's pick", includeOptimized, (v) => { includeOptimized = v; })));
  }
  draw();

  const run = btn("Compare", { variant: "primary", ico: "compare", onClick: async () => {
    mount(resultBox);
    const bad = slots.find((s) => s.value == null || Number.isNaN(s.value) || !s.name.trim());
    if (bad) return mount(resultBox, errorBlock({ title: "Complete each scenario", message: "Every scenario needs a name and a value.", issues: [] }));
    try {
      const res = await withBusy(run, () => api.post(`/causal-runs/${sel().causalRunId}/comparisons`, { incident_id: d.overview.selected_incident_id, scenarios: slots.map((s) => ({ name: s.name.trim().slice(0, 60), interventions: [{ variable: s.variable, type: "set", value: s.value }] })), saved_scenario_ids: [...savedPick], include_combined: includeCombined, include_optimized: includeOptimized }));
      drawResult(res);
    } catch (e) { mount(resultBox, errorBlock(describeError(e))); }
  } });

  function drawResult(res) {
    const rows = res.rows, best = res.best;
    const tbl = table({ columns: [
      { key: "name", label: "Option", render: (r) => h("div", { style: { minWidth: "150px" } }, h("span", { class: "row", style: { gap: "8px", flexWrap: "nowrap" } }, h("b", { style: { fontWeight: 500 } }, dn(r)), r.name === best ? badge("Best", "sev-critical") : null, r.safety_ok ? null : badge("Unsafe", "sev-high")), h("span", { class: "sub", style: { whiteSpace: "normal" } }, r.interventions.length ? r.interventions.join("; ") : KIND[r.kind])) },
      { key: "met", label: "Targets", render: (r) => badge(r.target_met ? "Met" : "Not met", r.target_met ? "ok" : "sev-medium") }, { key: "p", label: "Chance", num: true, render: (r) => (r.target_probability == null ? "–" : pct(r.target_probability)) },
      { key: "z", label: "Worst σ", num: true, render: (r) => fmt(r.worst_target_z_end, 1) }, { key: "cost", label: "Cost", num: true, render: (r) => fmt(r.cost, 1) },
      { key: "risk", label: "Risk", num: true, render: (r) => fmt(r.residual_risk, 2) }, { key: "obj", label: "Objective", num: true, render: (r) => fmt(r.objective, 2) }], rows, rowId: (r) => r.name });
    const items = rows.map((r) => ({ label: dn(r), value: r.objective, accent: r.name === best }));
    const keys = [...new Set(res.outcomes.flatMap((o) => Object.keys(o.series)))], first = (res.outcomes[0].targets[0] || {}).variable || keys[0];
    let v = first; const tl = h("div");
    const COLORS = ["accent", "frost", "steel", "indigo", "mist"];
    const paintTl = () => mount(tl, lineChart({ height: 280, xTitle: "time steps from now", markers: [{ x: 0, label: "now" }], series: res.outcomes.filter((o) => o.series[v]).map((o, i) => ({ name: dn(o), color: o.kind === "baseline" ? "mist" : COLORS[i % COLORS.length], dash: o.kind === "baseline" ? "5 4" : null, width: o.name === best ? 2.6 : 1.6, points: o.series[v].steps.map((x, k) => [x, o.series[v].central[k]]) })) }),
      legend(res.outcomes.filter((o) => o.series[v]).map((o, i) => ({ label: dn(o), color: o.kind === "baseline" ? "mist" : COLORS[i % COLORS.length], dash: o.kind === "baseline" }))));
    paintTl();
    mount(resultBox, h("div", { class: "stack" },
      best ? h("div", { class: "hero" }, h("div", { class: "eyebrow" }, "Lowest objective that meets the targets safely"), h("h2", { style: { fontSize: "30px", fontWeight: 400, letterSpacing: "-0.03em" } }, dn(rows.find((r) => r.name === best) || { name: best })), h("p", { class: "muted", style: { marginTop: "8px" } }, "Ranked by the weighted sum of effort, disruption and residual risk. Lower is better."))
        : plainCallout(h("b", null, "No option meets the targets safely. "), "Compare the columns below to see which comes closest, or widen the options."),
      panel("Ranking", tbl, { flush: true }),
      h("div", { class: "grid" }, h("div", { class: "c-5" }, panel("Objective (lower is better)", columns({ items, height: 230 }))), h("div", { class: "c-7" }, panel("Predicted trajectories", tl, { tools: [select(keys.map((k) => ({ value: k, label: labelOf(k) })), v, (x) => { v = x; paintTl(); }, "sm")] }))),
      res.skipped.length ? plainCallout(h("b", null, "Skipped: "), res.skipped.map((s) => `${s.name || s.scenario || "scenario"} (${s.reason || s.message || "not valid"})`).join("; ")) : null,
      h("div", { class: "panel" }, h("div", { class: "panel-body" }, h("div", { class: "plane-title" }, "Explanations"), ...Object.entries(res.explanations).map(([name, x]) => accordion(dn(res.rows.find((r) => r.name === name) || { name }), explanationBlock(x)))))));
  }

  mount(resultBox, h("div", { class: "panel" }, h("div", { class: "panel-body" }, emptyState("Define two or three options and compare", "Each option sets one control to a value. The comparison also includes doing nothing, and optionally all options together and the optimizer's own pick."))));
  return h("div", null, head, h("div", { class: "grid" },
    h("div", { class: "c-4 sticky-side" }, h("div", { class: "panel" }, h("div", { class: "panel-head" }, h("h2", { class: "panel-title" }, "Options")), h("div", { class: "panel-body stack" }, form, run))),
    h("div", { class: "c-8" }, resultBox)));
}
