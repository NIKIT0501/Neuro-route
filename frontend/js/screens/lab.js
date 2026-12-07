import { h, pageHead, panel, btn, badge, field, select, input, toggle, segmented, fmt, labelOf, title, mount, errorBlock, plainCallout, callout, withBusy, toast, emptyState, loadingBlock, iconBtn } from "../ui.js";
import { api, describeError } from "../api.js";
import { loadDashboard, sel } from "../data.js";
import { store } from "../store.js";
import { seriesChart, variablePicker, outcomeSummary, targetsTable, downstreamTable, interventionCards, explanationBlock, warningsBlock } from "./_outcome.js";
import { guard, incidentSelect } from "./_shared.js";

export async function render(ctx) {
  const g = guard(ctx, "The intervention lab"); if (g) return g;
  const d = await loadDashboard();
  const wi = d.what_if;
  const head = pageHead("Act", "Intervention lab", "Ask what would happen if you changed a control. The result is a model estimate from the discovered causal structure, not a guarantee.", [incidentSelect(d.overview.incidents, d.overview.selected_incident_id)]);
  if (!wi.available) return h("div", null, head, h("div", { class: "panel" }, h("div", { class: "panel-body" }, emptyState("What-if is not available for this incident", wi.reason || "There is no failure incident with a control that could affect it."))));

  const ctl = new Map(wi.controllable.map((c) => [c.variable, c]));
  const names = [...ctl.keys()];
  const c0 = ctl.get(names.find((n) => wi.targets.includes(n)) || names[0]);
  let rows = [{ variable: c0.variable, type: "set", value: +Math.min(c0.max, c0.current_value + (c0.max - c0.min) * 0.25).toFixed(2), start_step: 0, ramp_steps: 0 }];
  let ensemble = true, horizon = "";
  let lastResult = null, chartVar = null;
  const formBox = h("div", { class: "stack" }), resultBox = h("div");

  const defaultFor = (r) => { const c = ctl.get(r.variable); r.value = r.type === "set" ? c.current_value : r.type === "delta" ? 0 : 1; };
  const rowView = (r, i) => {
    const c = ctl.get(r.variable);
    const numeric = h("input", { class: "input sm", type: "number", step: "any", value: r.value, style: { width: "110px" }, "aria-label": "Value", oninput: (e) => { r.value = e.target.value === "" ? null : +e.target.value; if (slider) slider.value = r.value; } });
    const slider = r.type === "set" ? h("input", { class: "range", type: "range", min: c.min, max: c.max, step: (c.max - c.min) / 200, value: r.value ?? c.current_value, "aria-label": "Value slider", oninput: (e) => { r.value = +e.target.value; numeric.value = r.value.toFixed(2); } }) : null;
    return h("div", { class: "inset stack", style: { gap: "12px" } },
      h("div", { class: "row between", style: { flexWrap: "nowrap" } }, h("div", { class: "grow" }, select(names.map((n) => ({ value: n, label: labelOf(n) })), r.variable, (v) => { r.variable = v; defaultFor(r); draw(); }, "sm")), rows.length > 1 ? iconBtn("trash", "Remove this change", () => { rows.splice(i, 1); draw(); }) : null),
      h("div", { class: "micro muted" }, `Now ${fmt(c.current_value)} · allowed ${fmt(c.min)} to ${fmt(c.max)}`),
      segmented([{ value: "set", label: "Set to" }, { value: "delta", label: "Add" }, { value: "scale", label: "Multiply by" }], r.type, (v) => { r.type = v; defaultFor(r); draw(); }),
      h("div", { class: "row", style: { flexWrap: "nowrap", gap: "12px" } }, numeric, h("div", { class: "grow" }, slider)),
      h("div", { class: "grid", style: { gap: "10px" } },
        h("div", { class: "c-6" }, field("Start at step", input({ type: "number", min: 0, value: r.start_step, class: "input sm", oninput: (e) => { r.start_step = Math.max(0, +e.target.value || 0); } }))),
        h("div", { class: "c-6" }, field("Ramp over steps", input({ type: "number", min: 0, value: r.ramp_steps, class: "input sm", oninput: (e) => { r.ramp_steps = Math.max(0, +e.target.value || 0); } }), "0 = immediate"))));
  };
  function draw() {
    mount(formBox, ...rows.map(rowView),
      rows.length < 5 ? btn("Add another change", { small: true, ico: "plus", onClick: () => { const free = names.find((n) => !rows.some((r) => r.variable === n)) || names[0]; const r = { variable: free, type: "set", value: null, start_step: 0, ramp_steps: 0 }; defaultFor(r); rows.push(r); draw(); } }) : null,
      h("div", { class: "row", style: { gap: "18px" } }, toggle("Uncertainty band", ensemble, (v) => { ensemble = v; }), h("div", { style: { width: "120px" } }, field("Horizon (steps)", input({ type: "number", min: 5, max: 1000, placeholder: "default", class: "input sm", oninput: (e) => { horizon = e.target.value; } })))));
  }
  draw();

  const runBtn = btn("Run simulation", { variant: "primary", ico: "play", onClick: async () => {
    mount(resultBox);
    const bad = rows.find((r) => r.value == null || Number.isNaN(r.value));
    if (bad) return mount(resultBox, errorBlock({ title: "Enter a value", message: `Give ${labelOf(bad.variable)} a number to apply.`, issues: [] }));
    try {
      const out = await withBusy(runBtn, async () => {
        const sc = await api.post(`/causal-runs/${sel().causalRunId}/scenarios`, { name: `Lab: ${rows.map((r) => labelOf(r.variable)).join(" + ")}`.slice(0, 120), incident_id: d.overview.selected_incident_id, interventions: rows.map((r) => ({ variable: r.variable, type: r.type, value: r.value, start_step: r.start_step, ramp_steps: r.ramp_steps })) });
        return api.post(`/scenarios/${sc.scenario_id}/simulations`, { ensemble, horizon_steps: horizon ? Math.max(5, Math.min(1000, +horizon)) : undefined });
      });
      lastResult = out; chartVar = null; drawResult();
    } catch (e) { mount(resultBox, errorBlock(describeError(e))); }
  } });

  function drawResult() {
    const { baseline, outcome, explanation } = lastResult;
    const first = outcome.targets[0] && outcome.targets[0].variable;
    chartVar = chartVar || (outcome.series[first] ? first : Object.keys(outcome.series)[0]);
    const chartBox = h("div");
    const paintChart = () => mount(chartBox, seriesChart(outcome, baseline, chartVar));
    paintChart();
    mount(resultBox, h("div", { class: "stack" },
      h("div", { class: "panel" }, h("div", { class: "panel-body" }, outcomeSummary(outcome))),
      panel("Predicted trajectory", h("div", null, chartBox), { tools: [variablePicker(outcome, chartVar, (v) => { chartVar = v; paintChart(); })] }),
      h("div", { class: "grid" }, h("div", { class: "c-12" }, panel("Targets", targetsTable(outcome), { flush: true }))),
      h("div", { class: "grid" }, h("div", { class: "c-6" }, panel("What you changed", interventionCards(outcome))), h("div", { class: "c-6" }, panel("Knock-on effects", downstreamTable(outcome), { flush: true }))),
      h("div", { class: "panel" }, h("div", { class: "panel-body" }, h("div", { class: "plane-title" }, "Explanation"), explanationBlock(explanation), warningsBlock(outcome)))));
  }

  const placeholder = h("div", { class: "panel" }, h("div", { class: "panel-body" }, emptyState("Set up a change and run it", "Pick a control on the left, choose a new value, and press Run. You'll see the predicted trajectory of the failing variables with and without your change.")));
  mount(resultBox, placeholder);
  return h("div", null, head, h("div", { class: "grid" },
    h("div", { class: "c-4 sticky-side" }, h("div", { class: "panel" }, h("div", { class: "panel-head" }, h("h2", { class: "panel-title" }, "Controls")), h("div", { class: "panel-body stack" },
      h("div", { class: "micro muted" }, `Incident ${d.overview.selected_incident_id} · targets: ${wi.targets.map(labelOf).join(", ")}`), formBox, runBtn))),
    h("div", { class: "c-8" }, resultBox)));
}
