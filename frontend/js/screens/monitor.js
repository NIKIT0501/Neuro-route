import { h, pageHead, panel, stat, btn, badge, sevBadge, chipStatic, toggleChip, fmt, pct, fmtTs, labelOf, title, table, bar, list, accordion, openDrawer, kv, errorBlock, tip } from "../ui.js";
import { api } from "../api.js";
import { loadDashboard, health, pollHealth, sel } from "../data.js";
import { sparkline } from "../charts.js";
import { guard } from "./_shared.js";

const VERDICT = {
  corroborated_physical: ["Physical shift, corroborated", "ok"],
  inconsistent_with_physical: ["Possible sensor fault", "sev-high"],
  ambiguous_leaf: ["Cannot tell (no downstream sensor)", "sev-normal"],
  weakly_corroborated: ["Weakly corroborated", "sev-medium"],
};

export async function render(ctx) {
  const g = guard(ctx, "The system monitor"); if (g) return g;
  const run = sel().causalRunId;
  const [d, diag] = await Promise.all([loadDashboard(), api.cached(`/causal-runs/${run}/sensor-diagnostics`)]);
  const nodes = d.causal_graph.nodes, quality = new Map(diag.variables.map((v) => [v.variable, v]));
  const anomalous = nodes.filter((n) => n.anomaly && n.anomaly.count > 0);
  const flagged = diag.variables.filter((v) => v.flags > 0);
  const meanRel = diag.variables.length ? diag.variables.reduce((a, v) => a + v.reliability, 0) / diag.variables.length : null;

  // ----- API health card (updates in place as the poller runs)
  const healthBox = h("div");
  const drawHealth = () => {
    if (!healthBox.isConnected && healthBox.dataset.drawn) { health.listeners.delete(drawHealth); return; }
    healthBox.dataset.drawn = "1";
    const last = health.history.filter((x) => isFinite(x)).slice(-1)[0];
    healthBox.replaceChildren(
      h("div", { class: "row", style: { gap: "10px" } }, h("span", { class: `dot ${health.ok ? "on" : "off"}` }), h("span", { class: "h3" }, health.ok == null ? "Checking…" : health.ok ? "API online" : "API offline")),
      h("div", { class: "num", style: { margin: "18px 0 4px" } }, last != null ? Math.round(last) : "–", h("small", null, "ms")),
      h("div", { class: "micro muted" }, "latest health round trip"),
      h("div", { style: { marginTop: "14px" } }, sparkline(health.history, { w: 220, h: 36 })),
      health.info ? h("div", { class: "micro muted", style: { marginTop: "10px" } }, `${health.info.service} v${health.info.version}`) : null);
  };
  health.listeners.add(drawHealth); drawHealth();

  const summary = h("div", { class: "panel" }, h("div", { class: "panel-body" }, h("div", { class: "stats" },
    stat("Monitored variables", fmt(nodes.length), { foot: `${nodes.filter((n) => n.role === "controllable").length} controllable` }),
    stat("Anomalous now", fmt(anomalous.length), { foot: anomalous.length ? "in this run's incidents" : "all clear" }),
    stat("Sensors with data issues", fmt(flagged.length), { foot: `${fmt(diag.flags.length)} flagged episodes` }),
    stat("Mean sensor reliability", meanRel == null ? "–" : pct(meanRel, 1), { foot: "share of rows free of faults" }))));

  // ----- sensor tiles
  const comps = [...new Set(nodes.map((n) => n.component))].sort();
  let compFilter = null, onlyAnom = false;
  const tiles = h("div", { style: { display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(230px, 1fr))", gap: "1px", background: "var(--line)", border: "1px solid var(--line)" } });
  const drawTiles = () => {
    tiles.replaceChildren(...nodes.filter((n) => (!compFilter || n.component === compFilter) && (!onlyAnom || (n.anomaly && n.anomaly.count > 0))).map((n) => {
      const q = quality.get(n.id), a = n.anomaly || {}, isA = a.count > 0;
      const t = h("button", { type: "button", class: "sensor-tile", style: { background: isA ? "var(--accent-wash)" : "var(--surface-2)", border: 0, boxShadow: isA ? "inset 2px 0 0 var(--accent)" : "none", textAlign: "left", padding: "14px 16px", color: "inherit", cursor: "pointer", display: "flex", flexDirection: "column", gap: "10px", minHeight: "128px" }, onclick: () => showNode(n, q) },
        h("div", { class: "row between", style: { alignItems: "flex-start", flexWrap: "nowrap" } }, h("div", { style: { minWidth: 0 } }, h("div", { style: { fontWeight: 500 } }, n.label), h("div", { class: "mono micro muted truncate" }, n.id)), isA ? sevBadge(a.max_severity) : h("span", { class: "micro muted" }, "Normal")),
        h("div", { class: "micro muted" }, `${title(n.role)} · ${title(n.component)}${n.unit ? " · " + n.unit : ""}`),
        h("div", { style: { marginTop: "auto" } }, h("div", { class: "row between micro muted", style: { marginBottom: "5px" } }, h("span", null, "Reliability"), h("span", { class: "mono" }, q ? pct(q.reliability, 1) : "–")), bar(q ? q.reliability : 0, "thin")));
      return t;
    }));
    if (!tiles.children.length) tiles.append(h("div", { class: "muted", style: { background: "var(--surface-2)", padding: "40px", textAlign: "center", gridColumn: "1 / -1" } }, "No variables match."));
  };
  function showNode(n, q) {
    const a = n.anomaly || {};
    openDrawer({ title: n.label, body: h("div", { class: "stack" },
      kv({ Variable: h("span", { class: "mono" }, n.id), Role: title(n.role), Component: title(n.component), Unit: n.unit || "–", "Anomalies in run": fmt(a.count || 0), "Worst severity": a.max_severity ? sevBadge(a.max_severity) : "None", Incidents: (a.incident_ids || []).join(", ") || "–" }),
      q ? h("div", null, h("div", { class: "plane-title" }, "Data health"), kv({ Reliability: pct(q.reliability, 2), Missing: pct(q.missing_fraction, 2), "Frozen steps": fmt(q.frozen_steps), "Spikes corrected": fmt(q.spikes_corrected), "Spikes remaining": fmt(q.n_spikes), "Flagged episodes": fmt(q.flags) })) : null,
      n.root_cause ? h("div", { class: "callout" }, h("b", null, "Hypothesised root cause"), ` of ${n.root_cause.incident_id} (ranking score ${Math.round(n.root_cause.confidence * 100)}/100)`) : null,
      btn("Show in causal graph", { ico: "graph", onClick: () => ctx.navigate("causal") })) });
  }
  const filters = h("div", { class: "toolbar" }, h("div", { class: "chips" },
    toggleChip("Only anomalous", false, (v) => { onlyAnom = v; drawTiles(); }),
    ...comps.map((c) => { const b = toggleChip(title(c), false, (v) => { compFilter = v ? c : null; filters.querySelectorAll(".chip[data-comp]").forEach((x) => x !== b && x.setAttribute("aria-pressed", "false")); drawTiles(); }); b.dataset.comp = c; return b; })));
  drawTiles();

  // ----- diagnostics
  const qTable = table({
    columns: [
      { key: "variable", label: "Variable", render: (v) => h("div", null, labelOf(v.variable), h("span", { class: "sub mono" }, v.variable)) },
      { key: "reliability", label: "Reliability", render: (v) => h("div", { style: { width: "120px" } }, bar(v.reliability, "thin")), },
      { key: "r", label: "", num: true, render: (v) => pct(v.reliability, 1) },
      { key: "missing_fraction", label: "Missing", num: true, render: (v) => pct(v.missing_fraction, 1) },
      { key: "frozen_steps", label: "Frozen steps", num: true, render: (v) => fmt(v.frozen_steps) },
      { key: "spikes_corrected", label: "Spikes fixed", num: true, render: (v) => fmt(v.spikes_corrected) },
      { key: "flags", label: "Flags", num: true, render: (v) => (v.flags ? badge(String(v.flags), "sev-medium") : h("span", { class: "muted" }, "0")) },
    ], rows: diag.variables.slice().sort((a, b) => a.reliability - b.reliability),
  });
  const flagTable = table({
    columns: [
      { key: "variable", label: "Variable", render: (f) => labelOf(f.variable) },
      { key: "kind", label: "Kind", render: (f) => badge(title(f.kind), "sev-low") },
      { key: "start", label: "Window", render: (f) => `${fmtTs(f.start)} – ${fmtTs(f.end, false)}` },
      { key: "n_steps", label: "Steps", num: true, render: (f) => fmt(f.n_steps) },
      { key: "magnitude", label: "Size", num: true, render: (f) => (f.magnitude == null ? "–" : fmt(f.magnitude, 2)) },
      { key: "evidence", label: "Evidence", render: (f) => h("span", { class: "muted small", style: { whiteSpace: "normal", display: "block", minWidth: "260px" } }, f.evidence) },
    ], rows: diag.flags, empty: "No sensor faults flagged.",
  });
  const propList = diag.propagation.length ? h("div", { class: "stack", style: { gap: "10px" } }, diag.propagation.map((p) => {
    const [lbl, cls] = VERDICT[p.verdict] || [title(p.verdict), "sev-low"];
    return h("div", { class: "inset" }, h("div", { class: "row between" }, h("b", { style: { fontWeight: 500 } }, `${labelOf(p.variable)} · ${title(p.kind)}`), badge(lbl, cls)), h("p", { class: "muted small", style: { marginTop: "6px" } }, p.explanation));
  })) : h("p", { class: "muted" }, "No level shifts or drifts needed a physical-versus-sensor check.");

  return h("div", null,
    pageHead("Monitor", "System monitor", "Sensor status, data health and API availability for the loaded run.", [btn("Refresh", { ico: "refresh", onClick: () => { pollHealth(); ctx.rerender(); } })]),
    h("div", { class: "grid" }, h("div", { class: "c-4" }, panel("API health", healthBox)), h("div", { class: "c-8" }, summary)),
    h("div", { class: "section" }, h("div", { class: "panel flush" }, h("div", { class: "panel-head" }, h("h2", { class: "panel-title" }, "Sensors"), h("span", { class: "micro muted" }, `${nodes.length} variables`)), filters, tiles)),
    h("div", { class: "grid" }, h("div", { class: "c-7" }, panel("Sensor reliability", qTable, { flush: true })), h("div", { class: "c-5" }, panel("Is it the plant or the sensor?", propList))),
    h("div", { class: "section" }, panel("Flagged sensor episodes", flagTable, { flush: true })),
    diag.warnings.length || diag.limitations.length ? h("div", { class: "section panel" }, h("div", { class: "panel-body" }, diag.warnings.length ? accordion(`Warnings (${diag.warnings.length})`, list(diag.warnings)) : null, accordion("Limits of the sensor checks", list(diag.limitations)))) : null);
}
