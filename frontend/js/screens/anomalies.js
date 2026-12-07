import { h, pageHead, panel, stat, btn, badge, sevBadge, toggleChip, select, field, fmt, pct, fmtTs, fmtRange, minutesBetween, labelOf, title, table, pager, barlist, openDrawer, kv, list, accordion, segmented, errorBlock, tip } from "../ui.js";
import { api, describeError } from "../api.js";
import { loadDashboard, sel } from "../data.js";
import { timelineChart } from "../charts.js";
import { guard } from "./_shared.js";

const SEVS = ["CRITICAL", "HIGH", "MEDIUM", "LOW"];

export async function render(ctx) {
  const g = guard(ctx, "Anomaly detection"); if (g) return g;
  const d = await loadDashboard();
  const runId = d.overview.anomaly_run_id;
  const [run, stats] = await Promise.all([api.cached(`/anomaly-runs/${runId}`), api.cached(`/anomaly-runs/${runId}/statistics`)]);
  const f = { severity: new Set(), variable: "", method: "", type: "", sort: "time", offset: 0 };
  const limit = 12;
  const timelineBox = h("div"), tableBox = h("div"), pagerBox = h("div");

  const query = (extra = {}) => ({ severity: [...f.severity], variable: f.variable || undefined, method: f.method || undefined, anomaly_type: f.type || undefined, sort: f.sort, ...extra });
  const detail = (a) => openDrawer({ title: `Anomaly #${a.id}`, body: h("div", { class: "stack" },
    h("div", { class: "row" }, sevBadge(a.severity), badge(title(a.anomaly_type), "plain"), badge(a.method, "plain"), a.contextual ? badge("Contextual", "plain") : null),
    h("p", { class: "lead" }, a.explanation),
    kv({ Variable: a.variable === "multivariate" ? "Several sensors together" : labelOf(a.variable), Direction: title(a.direction), "First alarm": fmtTs(a.detected_at), "Estimated onset": fmtTs(a.onset_at), Ended: fmtTs(a.end_at), Peak: fmtTs(a.peak_at), Duration: `${fmt(a.duration_steps)} steps`,
      Observed: a.observed_value == null ? "–" : `${fmt(a.observed_value)} ${a.unit}`, Expected: a.expected_value == null ? "–" : `${fmt(a.expected_value)} ${a.unit}`, Score: `${fmt(a.score, 2)} (alarm threshold ${fmt(a.threshold, 2)})` }),
    h("div", { class: "callout plain" }, h("b", null, "Why this severity: "), a.severity_basis)) });

  async function draw() {
    try {
      const [tl, pg] = await Promise.all([api.get(`/anomaly-runs/${runId}/anomalies`, query({ limit: 150, sort: "time" })), api.get(`/anomaly-runs/${runId}/anomalies`, query({ limit, offset: f.offset }))]);
      timelineBox.replaceChildren(timelineChart({ onPick: (it) => detail(it.data), items: tl.items.map((a) => ({
        row: a.variable === "multivariate" ? "Multivariate (joint)" : labelOf(a.variable), start: Date.parse(a.onset_at), end: Math.max(Date.parse(a.end_at), Date.parse(a.onset_at) + 60000), sev: a.severity, data: a, label: `${a.severity} anomaly on ${a.variable}`,
        tip: [h("div", null, h("b", null, `${title(a.anomaly_type)} · ${a.variable}`)), h("div", { class: "muted" }, `${fmtRange(a.onset_at, a.end_at)}`), h("div", null, `${a.severity} · ${a.method} · ${fmt(a.duration_steps)} steps`)] })) }));
      if (tl.total > tl.items.length) timelineBox.append(h("div", { class: "micro muted", style: { marginTop: "8px" } }, `Showing the first ${tl.items.length} of ${fmt(tl.total)} matching anomalies on the timeline; the table below pages through all of them.`));
      tableBox.replaceChildren(table({ columns: [
        { key: "detected_at", label: "Detected", render: (a) => h("div", null, fmtTs(a.detected_at), h("span", { class: "sub" }, `onset ${fmtTs(a.onset_at, false)}`)) },
        { key: "variable", label: "Variable", render: (a) => h("div", null, a.variable === "multivariate" ? "Several sensors" : labelOf(a.variable), h("span", { class: "sub" }, `${title(a.anomaly_type)} · ${a.direction}`)) },
        { key: "severity", label: "Severity", render: (a) => sevBadge(a.severity) }, { key: "method", label: "Method", render: (a) => h("span", { class: "mono small" }, a.method) },
        { key: "duration_steps", label: "Duration", num: true, render: (a) => `${fmt(a.duration_steps)} steps` }, { key: "score", label: "Score / threshold", num: true, render: (a) => `${fmt(a.score, 1)} / ${fmt(a.threshold, 1)}` }],
        rows: pg.items, rowId: (a) => a.id, onRow: detail, empty: "No anomalies match these filters." }));
      pagerBox.replaceChildren(pager({ offset: f.offset, limit, total: pg.total, onChange: (o) => { f.offset = o; draw(); } }));
    } catch (e) { tableBox.replaceChildren(errorBlock(describeError(e), draw)); }
  }
  const refilter = () => { f.offset = 0; draw(); };

  const filters = h("div", { class: "toolbar" },
    h("div", { class: "field" }, h("label", null, "Severity"), h("div", { class: "chips" }, SEVS.map((sv) => toggleChip(title(sv.toLowerCase()), false, (on) => { on ? f.severity.add(sv) : f.severity.delete(sv); refilter(); })))),
    field("Variable", select([{ value: "", label: "All" }, ...Object.keys(stats.by_variable).sort().map((v) => ({ value: v, label: v === "multivariate" ? "Multivariate (joint)" : labelOf(v) }))], f.variable, (v) => { f.variable = v; refilter(); }, "sm")),
    field("Method", select([{ value: "", label: "All" }, ...stats.by_method.map((m) => ({ value: m.method, label: m.method }))], f.method, (v) => { f.method = v; refilter(); }, "sm")),
    field("Type", select([{ value: "", label: "All" }, ...Object.keys(stats.by_type).map((t) => ({ value: t, label: title(t) }))], f.type, (v) => { f.type = v; refilter(); }, "sm")),
    h("div", { class: "field" }, h("label", null, "Sort"), segmented([{ value: "time", label: "Time" }, { value: "severity", label: "Severity" }, { value: "score", label: "Score" }], f.sort, (v) => { f.sort = v; refilter(); })));

  const hi = (stats.by_severity.CRITICAL || 0) + (stats.by_severity.HIGH || 0);
  const summary = h("div", { class: "panel" }, h("div", { class: "panel-body" }, h("div", { class: "stats" },
    stat("Anomalies", fmt(stats.total), { foot: `${fmt(hi)} high or critical` }), stat("Detection methods", fmt(stats.by_method.length), { foot: stats.by_method.map((m) => m.method).join(" · ") }),
    stat("Mean duration", stats.mean_duration_steps == null ? "–" : fmt(stats.mean_duration_steps, 0), { foot: "steps per anomaly" }),
    stat("Monitored window", stats.first_detected_at ? `${fmtTs(stats.first_detected_at)}` : "–", { big: false, foot: stats.last_detected_at ? `to ${fmtTs(stats.last_detected_at)}` : null }))));

  // evaluation (synthetic data only)
  const evalBox = h("div");
  api.get(`/anomaly-runs/${runId}/evaluation`).then((ev) => {
    const rows = Object.values(ev.methods);
    evalBox.append(h("div", { class: "section panel flush" }, h("div", { class: "panel-head" }, h("h2", { class: "panel-title" }, "Accuracy against ground truth (synthetic data)")),
      table({ columns: [{ key: "method", label: "Method", render: (m) => h("span", { class: "mono small" }, m.method) }, { key: "precision", label: "Precision", num: true, render: (m) => pct(m.precision, 1) }, { key: "recall", label: "Recall", num: true, render: (m) => pct(m.recall, 1) },
        { key: "f1", label: "F1", num: true, render: (m) => (m.f1 == null ? "–" : fmt(m.f1, 3)) }, { key: "false_positive_rate", label: "False-alarm rate", num: true, render: (m) => pct(m.false_positive_rate, 2) },
        { key: "ep", label: "Episodes found", num: true, render: (m) => `${m.episodes_detected}/${m.episodes}` }, { key: "lat", label: "Median delay", num: true, render: (m) => (m.median_latency_steps == null ? "–" : `${fmt(m.median_latency_steps, 0)} steps`) }], rows }),
      h("div", { class: "panel-body" }, accordion("Read this before trusting the scores", list(ev.limitations)))));
  }).catch(() => { /* no ground truth for this dataset: nothing to show */ });

  draw();
  return h("div", null,
    pageHead("Monitor", "Anomaly detection", `Run ${runId} · trained on the first ${fmt(run.train_steps)} steps · methods: ${run.methods.join(", ")}`, [btn("Open Root Cause Analysis", { ico: "root", onClick: () => ctx.navigate("rootcause") })]),
    summary,
    h("div", { class: "section panel" }, h("div", { class: "panel-head" }, h("h2", { class: "panel-title" }, "Timeline"), h("span", { class: "micro muted" }, "Select a bar for details")), h("div", { class: "panel-body" }, timelineBox)),
    h("div", { class: "grid" },
      h("div", { class: "c-4" }, panel("By method", barlist(stats.by_method.map((m) => ({ label: m.method, value: m.n_anomalies }))))),
      h("div", { class: "c-4" }, panel("By type", barlist(Object.entries(stats.by_type).map(([k, v]) => ({ label: title(k), value: v })), { cls: "steel" }))),
      h("div", { class: "c-4" }, panel("By variable", barlist(Object.entries(stats.by_variable).sort((a, b) => b[1] - a[1]).slice(0, 7).map(([k, v]) => ({ label: k === "multivariate" ? "Multivariate" : labelOf(k), value: v })), { cls: "slate" })))),
    h("div", { class: "section panel flush" }, h("div", { class: "panel-head" }, h("h2", { class: "panel-title" }, "All anomalies")), filters, tableBox, pagerBox),
    evalBox,
    run.notes && run.notes.length ? h("div", { class: "section panel" }, h("div", { class: "panel-body" }, accordion("Notes on this run", list(run.notes)))) : null);
}
