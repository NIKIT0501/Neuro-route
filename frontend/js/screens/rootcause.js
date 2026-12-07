import { h, pageHead, panel, stat, btn, badge, sevBadge, levelBadge, chipStatic, fmt, pct, fmtTs, fmtRange, minutesBetween, labelOf, title, table, bar, list, accordion, kv, plainCallout, callout, emptyState } from "../ui.js";
import { api } from "../api.js";
import { loadDashboard, loadRootCauses } from "../data.js";
import { store } from "../store.js";
import { ring } from "../charts.js";
import { guard, kindLabel } from "./_shared.js";

const COMP = { mechanism_shift: "Mechanism shift", onset_precedence: "Onset precedence", downstream_coverage: "Downstream coverage" };
const REL = { data_quality: "Data quality", anomaly_detection: "Anomaly detection", causal_structure: "Causal structure", root_cause: "Root-cause ranking", intervention_prediction: "Intervention prediction", optimization: "Optimization" };

export async function render(ctx) {
  const g = guard(ctx, "Root cause analysis"); if (g) return g;
  const [d, page] = await Promise.all([loadDashboard(), loadRootCauses()]);
  const selId = d.overview.selected_incident_id;
  const inc = page.items.find((i) => i.id === selId) || page.items[0];

  const listPanel = h("div", { class: "panel flush" }, h("div", { class: "panel-head" }, h("h2", { class: "panel-title" }, "Incidents"), h("span", { class: "micro muted" }, String(page.items.length))),
    h("div", null, page.items.map((i) => {
      const top = i.hypotheses[0], on = inc && i.id === inc.id;
      return h("button", { type: "button", onclick: () => store.set({ incidentId: i.id }), "aria-pressed": String(on), style: { display: "block", width: "100%", textAlign: "left", background: on ? "var(--accent-wash)" : "transparent", border: 0, borderBottom: "1px solid var(--line-faint)", boxShadow: on ? "inset 2px 0 0 var(--accent)" : "none", padding: "14px var(--pad)", color: "inherit", cursor: "pointer" } },
        h("div", { class: "row between", style: { flexWrap: "nowrap" } }, h("b", { style: { fontWeight: 500 } }, i.id), sevBadge(i.max_severity)),
        h("div", { class: "micro muted", style: { margin: "4px 0 8px" } }, `${kindLabel(i.kind)} · ${fmtRange(i.start, i.end)}`),
        top ? h("div", { class: "small" }, h("span", { class: "muted" }, "Leading hypothesis  "), labelOf(top.root_variable), h("span", { class: "mono muted" }, `  ${Math.round(top.confidence * 100)}`)) : h("div", { class: "small muted" }, i.note || "No root-cause hypothesis"));
    })));

  if (!inc) return h("div", null, pageHead("Analyse", "Root cause analysis"), h("div", { class: "panel" }, h("div", { class: "panel-body" }, emptyState("No incidents", "The detector found nothing to explain in this run."))));

  const hypCard = (hy, open) => {
    const comps = Object.entries(hy.components).map(([k, v]) => h("div", { class: "bl", style: { display: "grid", gridTemplateColumns: "150px 1fr 70px", gap: "12px", alignItems: "center", fontSize: "13px" } }, h("span", { class: "muted" }, COMP[k] || title(k)), bar(v), h("span", { class: "mono right small" }, `${fmt(v, 2)} ×${fmt(page.weights[k] ?? 0, 2)}`)));
    const body = h("div", { class: "stack", style: { gap: "18px" } },
      h("p", { class: "lead" }, hy.explanation),
      h("div", null, h("div", { class: "plane-title" }, "Score components (value × weight)"), h("div", { class: "stack", style: { gap: "10px" } }, comps),
        h("div", { class: "micro muted", style: { marginTop: "10px" } }, `Mechanism shift z = ${hy.mechanism_shift_z == null ? "–" : fmt(hy.mechanism_shift_z, 1)} · estimated onset ${fmtTs(hy.onset_at)}`)),
      hy.downstream.length ? h("div", null, h("div", { class: "plane-title" }, "Downstream effects"), table({ columns: [
        { key: "variable", label: "Effect", render: (x) => labelOf(x.variable) }, { key: "path", label: "Path", render: (x) => h("span", { class: "small muted" }, x.path.map(labelOf).join(" → ")) },
        { key: "lag", label: "Lag", num: true, render: (x) => `${x.total_lag_steps} steps` }, { key: "pc", label: "Path conf.", num: true, render: (x) => pct(x.path_confidence) },
        { key: "tc", label: "Timing", render: (x) => (x.temporally_consistent == null ? "–" : badge(x.temporally_consistent ? "Consistent" : "Inconsistent", x.temporally_consistent ? "ok" : "sev-medium")) }], rows: hy.downstream })) : null,
      h("div", { class: "grid" }, h("div", { class: "c-6" }, h("div", { class: "plane-title" }, "Timing evidence"), list(hy.temporal_evidence)), h("div", { class: "c-6" }, h("div", { class: "plane-title" }, "Graph evidence"), list(hy.graph_evidence))),
      hy.alternatives.length ? h("div", null, h("div", { class: "plane-title" }, "Alternatives considered"), h("div", { class: "chips" }, hy.alternatives.map((a) => chipStatic(`${labelOf(a.variable)} · ${fmt(a.score, 2)}`)))) : null,
      hy.uncertainty.length ? plainCallout(h("b", null, "What could be wrong: "), h("ul", { class: "list", style: { marginTop: "6px" } }, hy.uncertainty.map((u) => h("li", null, u)))) : null,
      hy.supporting_anomalies.length ? accordion(`Supporting anomalies (${hy.supporting_anomalies.length})`, table({ columns: [{ key: "id", label: "#", num: true }, { key: "variable", label: "Variable", render: (a) => labelOf(a.variable) }, { key: "method", label: "Method" }, { key: "severity", label: "Severity", render: (a) => sevBadge(a.severity) }, { key: "onset_at", label: "Onset", render: (a) => fmtTs(a.onset_at) }], rows: hy.supporting_anomalies })) : null);
    const head = h("div", { class: "row", style: { gap: "18px", flexWrap: "nowrap", alignItems: "center" } }, ring(hy.confidence, { size: 64, stroke: 5, label: String(Math.round(hy.confidence * 100)) }),
      h("div", { class: "grow" }, h("div", { class: "micro muted" }, `Hypothesis ${hy.rank}`), h("div", { class: "h3" }, hy.label), h("div", { class: "mono micro muted" }, hy.root_variable)), h("span", { class: "micro muted nowrap" }, `score ${fmt(hy.score, 2)}`));
    return open ? h("div", { class: "panel" }, h("div", { class: "panel-body" }, head, h("div", { style: { height: "18px" } }), body))
      : h("details", { class: "panel" }, h("summary", { style: { listStyle: "none", cursor: "pointer", padding: "var(--pad)" } }, head), h("div", { class: "panel-body", style: { paddingTop: 0 } }, body));
  };

  const header = h("div", { class: "panel" }, h("div", { class: "panel-body" },
    h("div", { class: "row between", style: { marginBottom: "14px" } }, h("div", null, h("div", { class: "eyebrow" }, kindLabel(inc.kind)), h("h2", { class: "h3" }, inc.id)), h("div", { class: "row" }, sevBadge(inc.max_severity), h("span", { class: "muted small" }, `${fmtRange(inc.start, inc.end)} · ${minutesBetween(inc.start, inc.end)} min · ${fmt(inc.n_anomalies)} anomalies`))),
    h("div", { class: "grid" }, h("div", { class: "c-6" }, h("div", { class: "plane-title" }, "Anomalous variables"), h("div", { class: "chips" }, inc.anomalous_variables.map((v) => chipStatic(labelOf(v))))),
      h("div", { class: "c-6" }, h("div", { class: "plane-title" }, "Explained by upstream causes"), inc.explained_variables.length ? h("div", { class: "chips" }, inc.explained_variables.map((v) => chipStatic(labelOf(v)))) : h("span", { class: "muted small" }, "None"))),
    inc.note ? h("div", { style: { marginTop: "14px" } }, plainCallout(inc.note)) : null));

  // reliability of the selected incident
  const rel = d.explanation.reliability;
  const relCards = Object.entries(rel.components).map(([k, c]) => h("div", { class: "inset" },
    h("div", { class: "row between", style: { marginBottom: "10px" } }, h("b", { style: { fontWeight: 500 } }, REL[k] || title(k)), levelBadge(c.level)), bar(c.score, c.level === "high" ? "" : "steel"),
    h("div", { class: "micro muted", style: { margin: "8px 0" } }, c.covers),
    accordion(`Signals (${c.signals.length})`, h("div", { class: "stack", style: { gap: "8px" } }, c.signals.map((s) => h("div", { class: "small" }, h("div", { class: "row between", style: { flexWrap: "nowrap" } }, h("span", null, title(s.name)), h("span", { class: "mono muted" }, `${fmt(s.value, 2)} → ${fmt(s.score, 2)}`)), h("div", { class: "micro muted" }, s.basis))))),
    c.caps.length ? h("div", { class: "micro", style: { color: "var(--fg-2)", marginTop: "4px" } }, `Capped: ${c.caps.map((x) => x.reason || x).join("; ")}`) : null,
    c.warnings.length ? h("div", { class: "micro muted", style: { marginTop: "4px" } }, c.warnings.join(" ")) : null));

  const hyps = inc.hypotheses.length ? inc.hypotheses.slice(0, 5).map((hy, i) => hypCard(hy, i === 0)) : [plainCallout("No root-cause hypothesis was produced for this incident.")];
  return h("div", null,
    pageHead("Analyse", "Root cause analysis", page.method_note, [btn("See it in the graph", { ico: "graph", onClick: () => ctx.navigate("causal") })]),
    h("div", { class: "grid" }, h("div", { class: "c-4 sticky-side" }, listPanel),
      h("div", { class: "c-8" }, h("div", { class: "stack" }, header, ...hyps))),
    h("div", { class: "section panel" }, h("div", { class: "panel-head" }, h("h2", { class: "panel-title" }, "How much to trust this"), h("div", { class: "row" }, h("span", { class: "micro muted" }, "Overall"), levelBadge(rel.overall))),
      h("div", { class: "panel-body" }, h("p", { class: "lead", style: { marginBottom: "16px" } }, rel.causal_statement), h("div", { class: "grid" }, relCards.map((c) => h("div", { class: "c-3" }, c))),
        h("div", { style: { marginTop: "14px" } }, callout(h("b", null, "Limiting factor: "), `${REL[rel.limiting_component] || title(rel.limiting_component)}. `, rel.method_note)),
        h("div", { style: { marginTop: "6px" } }, accordion("Warnings and limits", list([...rel.warnings, ...d.explanation.limitations]))))));
}
