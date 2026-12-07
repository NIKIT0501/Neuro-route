// Shared renderers for a simulated outcome (ScenarioOutcome), used by the Intervention Lab, Comparison and Optimization screens.
import { h, badge, levelBadge, sevBadge, fmt, pct, labelOf, title, table, list, accordion, kv, plainCallout, callout, select, bar } from "../ui.js";
import { lineChart, legend, ring } from "../charts.js";

const pairs = (xs, ys) => xs.map((x, i) => [x, ys[i]]);

export function seriesChart(outcome, baseline, variable, height = 280) {
  const so = outcome.series[variable], sb = baseline && baseline.series[variable];
  if (!so) return h("div", { class: "muted" }, "No series for this variable.");
  const series = [];
  if (so.observed_steps.length) series.push({ name: "Observed", color: "frost", width: 1.4, points: pairs(so.observed_steps, so.observed) });
  if (sb) series.push({ name: "No action", color: "mist", dash: "5 4", width: 1.5, points: pairs(sb.steps, sb.central), band: sb.lo && sb.hi ? { lo: pairs(sb.steps, sb.lo), hi: pairs(sb.steps, sb.hi) } : null });
  series.push({ name: "With action", color: "indigo", width: 2.2, points: pairs(so.steps, so.central), band: so.lo && so.hi ? { lo: pairs(so.steps, so.lo), hi: pairs(so.steps, so.hi) } : null });
  const box = h("div", null, lineChart({ series, height, unit: so.unit || "", xTitle: "time steps from now", markers: [{ x: 0, label: "now" }] }),
    legend([{ label: "Observed", color: "frost" }, { label: "No action", color: "mist", dash: true }, { label: "With action", color: "indigo" }, { label: "Uncertainty band", color: "indigo", box: true }]));
  return box;
}

export function variablePicker(outcome, current, onChange) {
  const keys = Object.keys(outcome.series);
  return select(keys.map((k) => ({ value: k, label: labelOf(k) })), current, onChange, "sm");
}

export function metric(label, value, foot) { return h("div", null, h("div", { class: "stat-label" }, label), h("div", { class: "num sm" }, value), foot ? h("div", { class: "stat-foot" }, foot) : null); }

export function outcomeSummary(o) {
  const probTxt = o.target_probability == null ? "–" : String(Math.round(o.target_probability * 100));
  return h("div", { class: "row", style: { gap: "28px", alignItems: "center" } },
    h("div", { class: "row", style: { gap: "14px", flexWrap: "nowrap" } }, ring(o.target_probability ?? (o.target_met ? 1 : 0), { size: 76, label: probTxt }), h("div", null, badge(o.target_met ? "Targets met" : "Targets not met", o.target_met ? "ok" : "sev-medium"), h("div", { class: "micro muted", style: { marginTop: "6px", maxWidth: "20ch" } }, "model-estimated chance the targets are met"))),
    metric("Effort cost", fmt(o.cost.total, 1), o.cost.label), metric("Disruption", fmt(o.disruption, 2), "0 = none"), metric("Residual risk", fmt(o.residual_risk, 2), o.residual_risk_lo != null ? `band ${fmt(o.residual_risk_lo, 2)} – ${fmt(o.residual_risk_hi, 2)}` : null),
    h("div", null, h("div", { class: "stat-label" }, "Confidence"), levelBadge(o.confidence.level), h("div", { class: "stat-foot" }, o.settle_step != null ? `settles in ~${o.settle_step} steps` : "does not settle in horizon")));
}

export function targetsTable(o) {
  return h("div", null, h("div", { class: "micro muted", style: { padding: "0 14px 8px" } }, "Deviation is how many standard deviations the variable sits from what its causes predict (σ). Under about 3 is treated as recovered."), table({ columns: [
    { key: "variable", label: "Target", render: (t) => labelOf(t.variable) },
    { key: "now", label: "Now (σ)", num: true, render: (t) => fmt(t.z_now_observed, 1) },
    { key: "base", label: "No action (σ)", num: true, render: (t) => fmt(t.z_baseline_end, 1) },
    { key: "end", label: "With action (σ)", num: true, render: (t) => `${fmt(t.z_end, 1)}${t.z_end_lo != null ? ` (${fmt(t.z_end_lo, 1)} to ${fmt(t.z_end_hi, 1)})` : ""}` },
    { key: "sev", label: "Severity", render: (t) => h("span", { class: "row", style: { gap: "6px", flexWrap: "nowrap" } }, sevBadge(t.severity_now === "NONE" || t.severity_now === "NORMAL" ? null : t.severity_now), "→", sevBadge(t.severity_end === "NONE" || t.severity_end === "NORMAL" ? null : t.severity_end)) },
    { key: "met", label: "Met", render: (t) => badge(t.met ? "Yes" : "No", t.met ? "ok" : "sev-medium") },
    { key: "p", label: "Probability", num: true, render: (t) => (t.met_probability == null ? "–" : pct(t.met_probability)) }], rows: o.targets }));
}

export function downstreamTable(o) {
  if (!o.downstream.length) return h("p", { class: "muted", style: { padding: "var(--pad)" } }, "No other variables are predicted to change materially.");
  return table({ columns: [
    { key: "variable", label: "Variable", render: (x) => labelOf(x.variable) }, { key: "b", label: "End, no action", num: true, render: (x) => `${fmt(x.baseline_end)} ${x.unit || ""}` },
    { key: "e", label: "End, with action", num: true, render: (x) => `${fmt(x.end)} ${x.unit || ""}` },
    { key: "d", label: "Change", num: true, render: (x) => `${x.delta > 0 ? "+" : ""}${fmt(x.delta)}${x.delta_lo != null ? ` (${fmt(x.delta_lo)} to ${fmt(x.delta_hi)})` : ""}` }, { key: "z", label: "Δ (σ)", num: true, render: (x) => fmt(x.delta_z, 1) }], rows: o.downstream });
}

export function interventionCards(o) {
  if (!o.interventions.length) return plainCallout("No intervention: this is the do-nothing baseline.");
  return h("div", { class: "stack", style: { gap: "10px" } }, o.interventions.map((iv) => {
    const [lo, hi] = iv.allowed_range, span = hi - lo || 1, pc = (v) => `${Math.max(0, Math.min(100, ((v - lo) / span) * 100))}%`;
    return h("div", { class: "inset" },
      h("div", { class: "row between" }, h("b", { style: { fontWeight: 500 } }, labelOf(iv.variable)), h("span", { class: "row", style: { gap: "6px" } }, badge(title(iv.direction), "plain"), iv.hypothetical ? badge("Hypothetical", "sev-medium") : null)),
      h("div", { class: "mono", style: { margin: "8px 0 12px", fontSize: "14px" } }, `${fmt(iv.current_value)} → `, h("span", { class: "accent" }, fmt(iv.proposed_value)), ` ${iv.unit || ""}`, h("span", { class: "muted small" }, `  (${iv.type}${iv.ramp_steps ? `, ramp ${iv.ramp_steps} steps` : ""}, from step ${iv.start_step})`)),
      h("div", { style: { position: "relative", height: "6px", background: "var(--surface-4)" }, "aria-hidden": "true" },
        h("i", { style: { position: "absolute", left: pc(Math.min(iv.current_value, iv.proposed_value)), width: `calc(${pc(Math.max(iv.current_value, iv.proposed_value))} - ${pc(Math.min(iv.current_value, iv.proposed_value))})`, top: 0, bottom: 0, background: "var(--accent-wash-2)" } }),
        h("i", { style: { position: "absolute", left: pc(iv.current_value), top: "-3px", width: "2px", height: "12px", background: "var(--fg-3)" } }), h("i", { style: { position: "absolute", left: pc(iv.proposed_value), top: "-3px", width: "3px", height: "12px", background: "var(--accent-text)" } })),
      h("div", { class: "row between micro muted", style: { marginTop: "6px" } }, h("span", null, `${fmt(lo)}`), h("span", null, `allowed range ${iv.unit || ""}`), h("span", null, `${fmt(hi)}`)),
      iv.expected_effects && iv.expected_effects.length ? h("div", { class: "small muted", style: { marginTop: "10px" } }, `Expected to ${iv.expected_effects.map((e) => `${e.sign} ${labelOf(e.variable)}`).join(", ")}.`) : null,
      iv.safety_constraints.length ? h("div", { class: "micro muted", style: { marginTop: "6px" } }, `Constraints: ${iv.safety_constraints.join("; ")}`) : null);
  }));
}

export function explanationBlock(x) {
  const sec = (t, items) => (items && items.length ? accordion(t, list(items)) : null);
  return h("div", null,
    x.summary.length ? h("div", { style: { marginBottom: "10px" } }, list(x.summary)) : null,
    sec("Why this option", x.why_selected), sec("Why not the alternatives", x.why_not_alternatives), sec("Causal edges used", x.causal_edges_used), sec("Expected improvement", x.expected_improvement),
    sec("Constraints", x.constraints), sec("Uncertainty", x.uncertainty), sec("Limitations", x.limitations),
    x.disclaimer ? h("div", { style: { marginTop: "10px" } }, callout(x.disclaimer)) : null);
}

export function warningsBlock(o) {
  const items = [...(o.warnings || []), ...(o.safety && !o.safety.ok ? o.safety.violations.map((v) => v.message || JSON.stringify(v)) : []), ...(o.extrapolation_flag ? ["Part of the proposed change lies outside the range this plant has been observed in; treat the prediction with extra caution."] : []), ...o.confidence.basis];
  return items.length ? accordion(`Notes on confidence and safety (${items.length})`, list(items)) : null;
}
