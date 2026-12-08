import { Link } from "react-router-dom";
import { Activity, AlertTriangle, ArrowRight, FlaskConical, GitBranch, Lightbulb, Network, ShieldCheck, Sparkles, Database } from "lucide-react";
import { Badge, Button, Callout, Card, PageHead, SeverityBadge, Stat, levelTone } from "../components/ui";
import { BarList, Columns, PALETTE, Ring } from "../components/charts";
import { humanize, kindLabel } from "../lib/text";
import { GlowTile } from "../components/art/Glow";
import { WelcomeBlock } from "../components/WelcomeBlock";
import { RunGate } from "../components/RunContext";
import { IncidentSelect } from "../components/IncidentSelect";
import { MiniGraph } from "../components/MiniGraph";
import { api } from "../api/client";
import { useSelection } from "../store/selection";
import { ago, pct, titleCase, useAsync, when } from "../lib/hooks";
import { useOutletContext } from "react-router-dom";
import type { Anomaly } from "../api/types";

function timeline(an: Anomaly[]) {
  if (!an.length) return [];
  const ts = an.map((a) => +new Date(a.detected_at)), lo = Math.min(...ts), hi = Math.max(...ts), n = Math.min(14, Math.max(4, an.length)), span = (hi - lo) || 1;
  const b = Array.from({ length: n }, (_, i) => ({ label: new Date(lo + (span * i) / n).toLocaleDateString(undefined, { day: "numeric", month: "short" }), parts: [0, 0, 0] }));
  an.forEach((a) => { const i = Math.min(n - 1, Math.floor(((+new Date(a.detected_at) - lo) / span) * n)); b[i].parts[a.severity === "CRITICAL" || a.severity === "HIGH" ? 0 : a.severity === "MEDIUM" ? 1 : 2]++; });
  return b;
}

export default function Overview() {
  const sel = useSelection(); const ctx = useOutletContext<{ openGenerate: () => void }>();
  const runs = useAsync(() => (sel.datasetId ? api.causalRuns(sel.datasetId) : Promise.resolve([])), [sel.datasetId]);
  const sims = useAsync(() => (sel.causalRunId ? api.simulations(sel.causalRunId) : Promise.resolve([])), [sel.causalRunId]);
  return (
    <div className="page">
      <WelcomeBlock onNew={ctx.openGenerate} />
      <RunGate what="The overview">{(d, labels) => {
        const o = d.overview, st = d.anomaly_monitoring.statistics, inc = o.incidents.find((i) => i.id === o.selected_incident_id) ?? o.incidents[0];
        const top = d.explanation.root_cause_hypotheses[0], rel = d.explanation.reliability;
        const relScore = o.reliability_overall === "high" ? 0.9 : o.reliability_overall === "medium" ? 0.6 : 0.3;
        const crit = st.by_severity.CRITICAL + st.by_severity.HIGH;
        const byVar = Object.entries(st.by_variable).sort((a, b) => b[1] - a[1]).slice(0, 6);
        return (
          <div className="col" style={{ gap: 16 }}>
            <div className="grid">
              <div className="c-3"><Stat label="Incidents" value={o.n_incidents} hint="grouped from anomalies" icon={<AlertTriangle size={16} />} tone={o.n_incidents ? "bad" : "ok"} /></div>
              <div className="c-3"><Stat label="Anomalies" value={st.total} hint={`${crit} high or critical`} icon={<Activity size={16} />} tone="warn" /></div>
              <div className="c-3"><Stat label="Causal edges" value={o.n_edges} hint="lagged, directed" icon={<Network size={16} />} tone="aqua" /></div>
              <div className="c-3"><Stat label="Run reliability" value={<Badge tone={levelTone(o.reliability_overall)} dot>{titleCase(o.reliability_overall)}</Badge>} hint={`limited by ${o.reliability_limiting_component.replace(/_/g, " ")}`} icon={<ShieldCheck size={16} />} tone="ok" /></div>
            </div>

            <div className="grid">
              <div className="c-8"><Card title="Leading hypothesis" sub={inc ? `${titleCase(inc.id)} · ${when(inc.start)} to ${when(inc.end)}` : undefined} actions={<IncidentSelect incidents={o.incidents} labels={labels} />}>
                {top ? (
                  <div className="col" style={{ gap: 18 }}>
                    <div className="row" style={{ gap: 20, alignItems: "flex-start" }}>
                      <Ring value={top.confidence} size={92} color={PALETTE.violet}><div style={{ fontSize: 24, fontWeight: 700 }} className="num">{Math.round(top.confidence * 100)}</div><div className="tiny muted">evidence</div></Ring>
                      <div className="grow"><div className="eyebrow">Hypothesised root cause</div><div style={{ fontSize: 22, fontWeight: 650, letterSpacing: "-.02em", margin: "2px 0 6px" }}>{top.label}</div>
                        <p className="muted" style={{ maxWidth: "62ch" }}>{top.explanation}</p></div>
                    </div>
                    <div style={{ background: "var(--bg)", borderRadius: 12, padding: 10, border: "1px solid var(--border)" }}><MiniGraph graph={d.causal_graph} height={240} /></div>
                    <div className="row between wrap"><span className="small muted">Evidence index (ranking score {top ? top.score.toFixed(2) : "n/a"}), not a probability. Hypotheses are consistent with the data under stated causal assumptions.</span><Link to="/causal" className="row small" style={{ fontWeight: 600 }}>Explore the graph <ArrowRight size={14} /></Link></div>
                  </div>
                ) : <div className="muted">No root-cause hypothesis for this incident.</div>}
              </Card></div>
              <div className="c-4"><div className="col">
                <Card title="System health" sub="Pipeline status"><div className="col" style={{ gap: 11 }}>
                  {d.pipeline.map((p) => <div key={p.stage} className="row between small"><span className="row" style={{ gap: 8 }}><i className={"hdot" + (p.status === "done" ? "" : " off")} style={p.status === "done" ? undefined : { background: "var(--border-strong)", boxShadow: "none" }} />{titleCase(p.stage)}</span><Badge tone={p.status === "done" ? "ok" : ""}>{p.status === "done" ? "Done" : titleCase(p.status)}</Badge></div>)}
                </div></Card>
                <Card title="Confidence"><div className="row" style={{ gap: 16 }}><Ring value={relScore} size={72} stroke={8} color={PALETTE.ok}><b className="num" style={{ fontSize: 15 }}>{titleCase(o.reliability_overall)}</b></Ring><p className="small muted">{rel?.causal_statement ?? "Reliability combines data quality, detection, structure and root-cause evidence."}</p></div></Card>
              </div></div>
            </div>

            <div className="grid">
              <div className="c-8"><Card title="Anomaly activity" sub="Detections over time, by severity" actions={<div className="legend"><span className="row" style={{ gap: 6 }}><i className="sw" style={{ background: PALETTE.bad }} />High / critical</span><span className="row" style={{ gap: 6 }}><i className="sw" style={{ background: PALETTE.warn }} />Medium</span><span className="row" style={{ gap: 6 }}><i className="sw" style={{ background: PALETTE.ok }} />Low</span></div>}>
                <Columns buckets={timeline(d.anomaly_monitoring.top_anomalies)} colors={[PALETTE.bad, PALETTE.warn, PALETTE.ok]} labels={["high/critical", "medium", "low"]} />
              </Card></div>
              <div className="c-4"><Card title="Most affected variables" sub="Anomalies per variable"><BarList items={byVar.map(([k, v]) => ({ label: labels[k] ?? titleCase(k), value: v }))} /></Card></div>
            </div>

            <div className="grid">
              <div className="c-7"><Card title="Active investigations" flush>
                <div className="table-wrap"><table className="t"><thead><tr><th>Incident</th><th>Severity</th><th>Top candidate</th><th className="r">Confidence</th></tr></thead><tbody>
                  {o.incidents.map((i) => <tr key={i.id} className="click" onClick={() => sel.set({ incidentId: i.id })} style={i.id === o.selected_incident_id ? { background: "var(--blue-50)" } : undefined}>
                    <td><b>{titleCase(i.id)}</b><div className="tiny muted">{i.kind} · {when(i.start)}</div></td><td><SeverityBadge s={i.max_severity} /></td>
                    <td>{i.top_root_candidate ? labels[i.top_root_candidate] ?? i.top_root_candidate : "n/a"}</td><td className="r num">{i.top_root_confidence != null ? pct(i.top_root_confidence) : "n/a"}</td></tr>)}
                </tbody></table></div>
              </Card></div>
              <div className="c-5"><Card title="Model insights" sub="Highlights from the analysis">
                <div className="col" style={{ gap: 10 }}>
                  {top?.temporal_evidence.slice(0, 1).map((t, i) => <Callout key={i}>{humanize(t, labels)}</Callout>)}
                  {top?.graph_evidence.slice(0, 1).map((t, i) => <Callout key={"g" + i}>{humanize(t, labels)}</Callout>)}
                  {d.explanation.sensor_warnings.slice(0, 1).map((w, i) => <Callout key={"w" + i} tone="warn">{humanize(w, labels)}</Callout>)}
                  {!top && <span className="muted">No insights for this incident.</span>}
                </div>
              </Card></div>
            </div>

            <div className="grid">
              <div className="c-7"><Card title="Recent analysis" sub="Runs and simulations for this dataset" flush>
                <div className="table-wrap"><table className="t"><thead><tr><th>Activity</th><th>Detail</th><th className="r">When</th></tr></thead><tbody>
                  {[...(sims.data ?? []).map((s) => ({ k: s.simulation_id, a: kindLabel(s.kind), b: humanize(s.summary, labels), t: s.created_at })), ...(runs.data ?? []).map((r) => ({ k: r.run_id, a: "Causal run", b: `${r.n_edges} edges · ${r.n_incidents} incidents`, t: r.created_at }))].sort((x, y) => +new Date(y.t) - +new Date(x.t)).slice(0, 6)
                    .map((r) => <tr key={r.k}><td><b>{r.a}</b></td><td className="muted" style={{ maxWidth: 360, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{r.b}</td><td className="r muted small">{ago(r.t)}</td></tr>)}
                </tbody></table></div>
              </Card></div>
              <div className="c-12"><div className="bento4">
                <GlowTile className="sm" to="/causal" kind="network" icon={Network} title="Explore the causal graph" text="See what drives what." />
                <GlowTile className="sm" to="/root-cause" kind="rings" icon={GitBranch} title="Review root causes" text="Ranked, with evidence." />
                <GlowTile className="sm" to="/simulation" kind="chart" icon={FlaskConical} title="Run a what-if" text="Test a change safely." />
                <GlowTile className="sm" to="/interventions" kind="steps" icon={Lightbulb} title="Find the smallest fix" text="Cheapest effective change." />
              </div></div>
            </div>
          </div>
        );
      }}</RunGate>
    </div>
  );
}
