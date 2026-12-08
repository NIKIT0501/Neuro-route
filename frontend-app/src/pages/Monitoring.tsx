import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { LineChart as LineIcon, Play, ShieldAlert } from "lucide-react";
import { api } from "../api/client";
import type { Anomaly, Dashboard, DatasetDetail, WhatIfResult } from "../api/types";
import { Badge, Button, Callout, Card, CardSkeleton, ErrorBlock, PageHead, SeverityBadge, Segmented, Select, Skeleton, Stat, Switch, levelTone, sevTone, useToast } from "../components/ui";
import { Legend, LineChart, PALETTE, Ring, Sparkline, type Line, type Marker } from "../components/charts";
import { RunGate } from "../components/RunContext";
import { IncidentSelect } from "../components/IncidentSelect";
import { useSelection } from "../store/selection";
import { fmt, pct, titleCase, useAsync, when } from "../lib/hooks";
import { detectorLabel } from "../lib/text";

const WIN = 500;
const sevColor = (s: string) => (s === "CRITICAL" || s === "HIGH" ? PALETTE.bad : s === "MEDIUM" ? PALETTE.warn : PALETTE.ok);

function MonitoringView({ d, labels, ds }: { d: Dashboard; labels: Record<string, string>; ds: DatasetDetail }) {
  const sel = useSelection(), toast = useToast();
  const inc = d.overview.incidents.find((i) => i.id === d.overview.selected_incident_id) ?? d.overview.incidents[0];
  const vars = ds.variables.map((v) => v.name);
  const [variable, setVariable] = useState<string>(inc?.anomalous_variables[0] ?? vars[0]);
  const [markers, setMarkers] = useState(true), [sevFilter, setSevFilter] = useState<"all" | "high">("all");
  const stepMs = ds.step_seconds * 1000, t0 = +new Date(ds.start);
  const idxOf = (iso: string) => Math.round((+new Date(iso) - t0) / stepMs);
  const incStart = inc ? idxOf(inc.start) : 0;
  const [offset, setOffset] = useState<number | null>(null);
  const maxOff = Math.max(0, ds.n_rows - WIN);
  const off = Math.max(0, Math.min(maxOff, offset ?? incStart - 120));
  const win = useAsync(() => api.preview(ds.id, WIN, off, "processed"), [ds.id, off]);
  const fmtX = (x: number) => new Date(t0 + x * stepMs).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

  const series = useMemo(() => {
    const w = win.data; if (!w) return null; const cols = w.columns, ti = cols.indexOf("timestamp");
    const out: Record<string, { x: number[]; y: number[] }> = {};
    vars.forEach((v) => { const ci = cols.indexOf(v); if (ci < 0) return; const x: number[] = [], y: number[] = []; w.rows.forEach((r, k) => { const val = r[ci]; if (typeof val === "number") { x.push(ti >= 0 && typeof r[ti] === "string" ? idxOf(String(r[ti])) : w.offset + k); y.push(val); } }); out[v] = { x, y }; });
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [win.data]);

  const s = series?.[variable];
  const anoms = d.anomaly_monitoring.top_anomalies.filter((a) => (a.variable === variable || a.related_variables.includes(variable)) && (sevFilter === "all" || a.severity === "HIGH" || a.severity === "CRITICAL"));
  const mk: Marker[] = useMemo(() => {
    if (!markers || !s) return [];
    return anoms.map((a) => ({ a, i: idxOf(a.peak_at) })).filter(({ i }) => i >= s.x[0] && i <= s.x[s.x.length - 1]).map(({ a, i }) => { let b = 0, dd = Infinity; s.x.forEach((v, k) => { const q = Math.abs(v - i); if (q < dd) { dd = q; b = k; } }); return { x: s.x[b], y: s.y[b], color: sevColor(a.severity), label: `${titleCase(a.severity.toLowerCase())} · ${detectorLabel(a.method)} · ${titleCase(a.anomaly_type)}` }; });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [markers, s, anoms.length, variable]);
  const lines: Line[] = s ? [{ id: "h", label: labels[variable] ?? variable, x: s.x, y: s.y, color: PALETTE.blue, width: 1.8 }] : [];

  /* forecast (model estimate, no intervention) */
  const [fc, setFc] = useState<WhatIfResult | null>(null), [fcBusy, setFcBusy] = useState(false), [fcErr, setFcErr] = useState<Error | null>(null);
  const ctl = d.what_if.controllable[0];
  const runForecast = async () => {
    if (!ctl) return; setFcBusy(true); setFcErr(null);
    try { const sc = await api.createScenario(sel.causalRunId!, { name: "Forecast (no change)", incident_id: d.overview.selected_incident_id, interventions: [{ variable: ctl.variable, type: "set", value: ctl.current_value, start_step: 0, ramp_steps: 0 }] });
      setFc(await api.simulate(sc.scenario_id, { ensemble: true })); toast("ok", "Forecast ready"); } catch (e) { setFcErr(e as Error); } finally { setFcBusy(false); }
  };
  const bs = fc?.baseline.series[variable];
  const fl: Line[] = bs ? [
    { id: "o", label: "Observed (recent)", x: bs.observed_steps, y: bs.observed, color: PALETTE.ink, width: 1.8 },
    { id: "p", label: "Predicted, no action", x: bs.steps, y: bs.central, color: PALETTE.violet, dashed: true, lo: bs.lo, hi: bs.hi },
  ] : [];
  const risk = fc?.baseline;

  return (<>
    <PageHead eyebrow="Monitor" title="Predictive Monitoring" text="Historical behaviour with detected anomalies, the model's forecast if nobody acts, and whether each sensor can be trusted." actions={<IncidentSelect incidents={d.overview.incidents} labels={labels} />} />
    <div className="col" style={{ gap: 16 }}>
      <div className="grid">
        <div className="c-3"><Stat label="Anomalies" value={d.anomaly_monitoring.statistics.total} hint={`${d.anomaly_monitoring.statistics.by_severity.CRITICAL} critical`} tone="bad" icon={<ShieldAlert size={16} />} /></div>
        <div className="c-3"><Stat label="Mean duration" value={fmt(d.anomaly_monitoring.statistics.mean_duration_steps, 0)} unit="steps" hint="per detection" /></div>
        <div className="c-3"><Stat label="Detectors" value={d.anomaly_monitoring.statistics.by_method.length} hint={d.anomaly_monitoring.statistics.by_method.map((m) => detectorLabel(m.method)).join(", ")} tone="aqua" /></div>
        <div className="c-3"><Stat label="Sensor warnings" value={d.explanation.sensor_warnings.length} hint="from sensor diagnostics" tone={d.explanation.sensor_warnings.length ? "warn" : "ok"} /></div>
      </div>

      <Card title="Historical trend" sub={`${fmtX(off)} to ${fmtX(off + WIN)} · ${WIN} steps`} actions={<>
        <div style={{ width: 220 }}><Select aria-label="Variable" value={variable} onChange={setVariable} options={vars.map((v) => ({ value: v, label: labels[v] ?? titleCase(v) }))} /></div>
        <Segmented value={sevFilter} onChange={setSevFilter} options={[{ value: "all", label: "All severities" }, { value: "high", label: "High+" }]} />
        <label className="row small" style={{ gap: 8 }}><Switch on={markers} onChange={setMarkers} label="Anomaly markers" />Markers</label></>}>
        {win.loading && !win.data ? <Skeleton h={300} /> : win.error ? <ErrorBlock error={win.error} onRetry={win.reload} /> : (
          <div className="col" style={{ gap: 10 }}>
            <LineChart ariaLabel={`Historical ${variable}`} lines={lines} markers={mk} height={300} formatX={fmtX} vline={inc && incStart >= off && incStart <= off + WIN ? { x: incStart, label: "incident start" } : undefined} />
            <div className="row between wrap"><Legend items={[{ label: labels[variable] ?? variable, color: PALETTE.blue }, ...(markers ? [{ label: "Anomaly peak", color: PALETTE.bad }] : [])]} />
              <div className="row"><Button size="sm" onClick={() => setOffset(Math.max(0, off - WIN))} disabled={off === 0}>Earlier</Button><Button size="sm" onClick={() => setOffset(incStart - 120)}>Jump to incident</Button><Button size="sm" onClick={() => setOffset(Math.min(maxOff, off + WIN))} disabled={off >= maxOff}>Later</Button></div></div>
            {markers && d.anomaly_monitoring.top_anomalies.length >= 100 && <span className="tiny muted">Markers show the 100 most recent detections returned by the dashboard.</span>}
          </div>)}
      </Card>

      <div className="grid">
        <div className="c-8"><Card title="Forecast without intervention" sub="Model-estimated projection with uncertainty band" actions={<Button variant="primary" size="sm" icon={<Play size={14} />} loading={fcBusy} disabled={!ctl} onClick={runForecast}>{fc ? "Re-run forecast" : "Run forecast"}</Button>}>
          {fcErr ? <ErrorBlock error={fcErr} onRetry={runForecast} /> : !fc ? <div className="empty"><LineIcon size={26} style={{ color: "var(--blue)" }} /><h3>No forecast yet</h3><p className="muted">Run the simulator once with no change applied to see where the system is heading and how uncertain that is.</p>{!ctl && <Callout tone="warn">This incident has no controllable variable, so the forecast is unavailable.</Callout>}</div>
            : bs ? <div className="col" style={{ gap: 10 }}><LineChart ariaLabel={`Forecast ${variable}`} lines={fl} vline={{ x: 0, label: "now" }} height={280} xLabel="time steps from now" /><Legend items={[{ label: "Observed", color: PALETTE.ink }, { label: "Predicted, no action", color: PALETTE.violet, dashed: true }]} /><span className="tiny muted">Shaded area is the uncertainty band from the bootstrap ensemble. Pick another variable above to see its forecast.</span></div>
              : <Callout tone="warn">The forecast has no series for {labels[variable] ?? variable}.</Callout>}
        </Card></div>
        <div className="c-4"><Card title="Failure risk if no action" sub="From the simulated baseline">
          {!risk ? <span className="small muted">Run the forecast to estimate the risk that targets stay out of range.</span> : (
            <div className="col" style={{ gap: 14 }}>
              <div className="row" style={{ gap: 16 }}><Ring value={risk.residual_risk} size={84} color={risk.residual_risk > .3 ? PALETTE.bad : PALETTE.ok}><b className="num" style={{ fontSize: 18 }}>{pct(risk.residual_risk)}</b></Ring>
                <div><div className="small muted">Residual risk</div><div className="small">band {pct(risk.residual_risk_lo)} to {pct(risk.residual_risk_hi)}</div><div style={{ marginTop: 6 }}><Badge tone={levelTone(risk.confidence.level)} dot>{titleCase(risk.confidence.level)} confidence</Badge></div></div></div>
              <dl className="kv"><dt>Chance targets recover</dt><dd className="num">{pct(risk.target_probability)}</dd>{risk.targets.map((t) => <><dt key={t.variable + "l"}>{labels[t.variable] ?? t.variable}</dt><dd key={t.variable + "v"} className="num">{fmt(t.z_baseline_end, 1)} σ</dd></>)}</dl>
              {risk.warnings.map((w, i) => <Callout key={i} tone="warn">{w}</Callout>)}
            </div>)}
        </Card></div>
      </div>

      <div className="grid">
        <div className="c-7"><Card title="Variable trends" sub="Same window, all variables" flush>
          {!series ? <div style={{ padding: 20 }}><CardSkeleton rows={4} /></div> : <div className="table-wrap"><table className="t"><thead><tr><th>Variable</th><th>Trend</th><th className="r">Latest</th><th className="r">Anomalies</th></tr></thead><tbody>
            {vars.map((v) => { const ss = series[v]; const n = d.anomaly_monitoring.statistics.by_variable[v] ?? 0; const meta = ds.variables.find((x) => x.name === v);
              return <tr key={v} className="click" onClick={() => setVariable(v)} style={v === variable ? { background: "var(--blue-50)" } : undefined}><td><b>{labels[v] ?? titleCase(v)}</b><div className="tiny muted">{meta?.unit}</div></td><td><Sparkline values={(ss?.y ?? []).filter((_, k) => k % 6 === 0)} color={n ? PALETTE.violet : PALETTE.blue} /></td><td className="r num">{ss?.y.length ? fmt(ss.y[ss.y.length - 1]) : "n/a"}</td><td className="r">{n ? <Badge tone="warn">{n}</Badge> : <span className="muted">0</span>}</td></tr>; })}</tbody></table></div>}
        </Card></div>
        <div className="c-5"><SensorHealth run={sel.causalRunId!} labels={labels} /></div>
      </div>

      <Card title="Detected anomalies" sub={`For ${labels[variable] ?? variable}`} flush>
        {anoms.length ? <div className="table-wrap"><table className="t"><thead><tr><th>Severity</th><th>Type</th><th>Method</th><th>Onset</th><th className="r">Duration</th><th>Explanation</th></tr></thead><tbody>
          {anoms.slice(0, 8).map((a: Anomaly) => <tr key={a.id}><td><SeverityBadge s={a.severity} /></td><td>{titleCase(a.anomaly_type)}</td><td>{detectorLabel(a.method)}</td><td className="muted small">{when(a.onset_at)}</td><td className="r num">{a.duration_steps} steps</td><td className="small muted" style={{ maxWidth: 360 }}>{a.explanation}</td></tr>)}</tbody></table></div>
          : <div style={{ padding: 20 }} className="muted small">No anomalies match this variable and filter.</div>}
      </Card>
    </div>
  </>);
}

function SensorHealth({ run, labels }: { run: string; labels: Record<string, string> }) {
  const diag = useAsync(() => api.diagnostics(run), [run]);
  return (
    <Card title="Sensor health" sub="Can the readings be taken at face value?" flush>
      {diag.loading && !diag.data ? <div style={{ padding: 20 }}><CardSkeleton rows={3} /></div> : diag.error ? <div style={{ padding: 16 }}><ErrorBlock error={diag.error} onRetry={diag.reload} /></div> : diag.data && (
        <div>
          {diag.data.variables.slice().sort((a, b) => a.reliability - b.reliability).slice(0, 6).map((v) => <div key={v.variable} className="sh-row"><span className="ellipsis" style={{ maxWidth: 170 }}>{labels[v.variable] ?? titleCase(v.variable)}</span><div className="bar grow"><i style={{ width: pct(v.reliability), background: v.reliability < .9 ? PALETTE.warn : undefined }} /></div><b className="num small">{pct(v.reliability, 1)}</b></div>)}
          {diag.data.propagation.slice(0, 2).map((p, i) => <div key={i} style={{ padding: "12px 20px", borderTop: "1px solid var(--border)" }}><Badge tone={p.verdict.includes("physical") ? "ok" : "warn"} dot>{titleCase(p.verdict)}</Badge><div className="small muted" style={{ marginTop: 4 }}>{labels[p.variable] ?? p.variable}: {p.explanation}</div></div>)}
        </div>)}
    </Card>
  );
}

export default function Monitoring() {
  const sel = useSelection();
  const ds = useAsync(() => (sel.datasetId ? api.dataset(sel.datasetId) : Promise.resolve(null)), [sel.datasetId]);
  return <div className="page"><RunGate what="Predictive monitoring">{(d, labels) => ds.error ? <ErrorBlock error={ds.error} onRetry={ds.reload} /> : !ds.data ? <CardSkeleton rows={6} /> : <MonitoringView d={d} labels={labels} ds={ds.data} />}</RunGate></div>;
}
