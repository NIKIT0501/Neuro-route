import { useMemo, useState } from "react";
import { FlaskConical, Play, Plus, Trash2 } from "lucide-react";
import { api } from "../api/client";
import type { Dashboard, Outcome, WhatIfResult } from "../api/types";
import { Accordion, Badge, Bullets, Button, Callout, Card, CardSkeleton, ErrorBlock, Field, PageHead, Segmented, Select, Skeleton, Slider, Stat, levelTone, useToast } from "../components/ui";
import { Legend, LineChart, PALETTE, Ring, type Line } from "../components/charts";
import { RunGate } from "../components/RunContext";
import { IncidentSelect } from "../components/IncidentSelect";
import { useSelection } from "../store/selection";
import { fmt, pct, titleCase, useAsync, ago } from "../lib/hooks";
import { humanize, kindLabel } from "../lib/text";

type Kind = "set" | "delta" | "scale";
type Row = { id: number; variable: string; type: Kind; value: number; ramp: number };
let rid = 1;

function Studio({ d, labels }: { d: Dashboard; labels: Record<string, string> }) {
  const sel = useSelection(), toast = useToast();
  const ctl = d.what_if.controllable;
  const incId = d.overview.selected_incident_id;
  const mk = (variable?: string): Row => { const c = ctl.find((x) => x.variable === variable) ?? ctl[0]; return { id: rid++, variable: c.variable, type: "set", value: c.current_value, ramp: 0 }; };
  const [rows, setRows] = useState<Row[]>(() => (ctl.length ? [mk()] : []));
  const [name, setName] = useState("My scenario"), [ensemble, setEnsemble] = useState(true);
  const [busy, setBusy] = useState(false), [err, setErr] = useState<Error | null>(null), [res, setRes] = useState<WhatIfResult | null>(null);
  const [view, setView] = useState<string>("");
  const hist = useAsync(() => api.simulations(sel.causalRunId!), [sel.causalRunId, res?.simulation_id]);

  if (!d.what_if.available || !ctl.length) return <><PageHead eyebrow="Simulate" title="Simulation Studio" /><Callout tone="warn">{d.what_if.reason ?? "This run has no controllable variable, so what-if simulation is unavailable."}</Callout></>;

  const meta = (v: string) => ctl.find((c) => c.variable === v)!;
  const upd = (id: number, p: Partial<Row>) => setRows((r) => r.map((x) => (x.id === id ? { ...x, ...p } : x)));
  const setVar = (id: number, v: string) => upd(id, { variable: v, type: "set", value: meta(v).current_value });
  const setType = (id: number, t: Kind, v: string) => upd(id, { type: t, value: t === "set" ? meta(v).current_value : t === "delta" ? 0 : 1 });
  const bounds = (r: Row) => { const m = meta(r.variable), span = m.max - m.min; return r.type === "set" ? [m.min, m.max] : r.type === "delta" ? [-span, span] : [0, 2]; };
  const finalVal = (r: Row) => { const c = meta(r.variable).current_value; return r.type === "set" ? r.value : r.type === "delta" ? c + r.value : c * r.value; };
  const outOfRange = (r: Row) => { const m = meta(r.variable), f = finalVal(r); return f < m.min || f > m.max; };
  const noChange = rows.every((r) => Math.abs(finalVal(r) - meta(r.variable).current_value) < 1e-9);
  const dup = new Set(rows.map((r) => r.variable)).size !== rows.length;
  const nameErr = !name.trim() ? "Give the scenario a name" : null;
  const bad = rows.some(outOfRange) || dup || !!nameErr || !rows.length;

  const run = async () => {
    setBusy(true); setErr(null);
    try {
      const sc = await api.createScenario(sel.causalRunId!, { name: name.trim(), incident_id: incId, interventions: rows.map((r) => ({ variable: r.variable, type: r.type, value: r.value, start_step: 0, ramp_steps: r.ramp })) });
      const out = await api.simulate(sc.scenario_id, { ensemble });
      setRes(out); setView(out.outcome.targets[0]?.variable ?? ""); toast("ok", "Simulation complete");
    } catch (e) { setErr(e as Error); toast("bad", (e as Error).message); } finally { setBusy(false); }
  };

  return (<>
    <PageHead eyebrow="Simulate" title="Simulation Studio" text="Change a controllable setting and see the model's estimate of what happens next, with uncertainty. Estimates come from the discovered causal graph, not from the real plant." actions={<IncidentSelect incidents={d.overview.incidents} labels={labels} />} />
    <div className="grid">
      <div className="c-4"><div className="col" style={{ gap: 16 }}>
        <Card title="Scenario" sub="Up to 5 interventions">
          <div className="col" style={{ gap: 14 }}>
            <Field label="Name" error={nameErr}><input className="input" value={name} maxLength={120} onChange={(e) => setName(e.target.value)} /></Field>
            {rows.map((r, n) => { const [lo, hi] = bounds(r), m = meta(r.variable), f = finalVal(r); return (
              <div key={r.id} className="iv">
                <div className="row between"><b className="small">Intervention {n + 1}</b>{rows.length > 1 && <button className="icon-btn" aria-label="Remove" onClick={() => setRows(rows.filter((x) => x.id !== r.id))}><Trash2 size={14} /></button>}</div>
                <Select aria-label="Variable" value={r.variable} onChange={(v) => setVar(r.id, v)} options={ctl.map((c) => ({ value: c.variable, label: labels[c.variable] ?? titleCase(c.variable) }))} />
                <Segmented value={r.type} onChange={(t) => setType(r.id, t, r.variable)} options={[{ value: "set", label: "Set to" }, { value: "delta", label: "Add" }, { value: "scale", label: "Multiply" }]} />
                <Slider label={`${r.type} value`} value={r.value} min={lo} max={hi} step={(hi - lo) / 200} onChange={(v) => upd(r.id, { value: v })} />
                <div className="row between small"><span className="muted">Now {fmt(m.current_value)}</span><b className="num" style={{ color: outOfRange(r) ? "var(--bad)" : undefined }}>Result {fmt(f)}</b><span className="muted">Range {fmt(m.min)} to {fmt(m.max)}</span></div>
                {outOfRange(r) && <span className="tiny" style={{ color: "var(--bad)" }}>Outside the allowed range.</span>}
                <Field label="Ramp (steps, 0 = immediate)"><input className="input" type="number" min={0} step={1} value={r.ramp} onChange={(e) => upd(r.id, { ramp: Math.max(0, Math.round(+e.target.value || 0)) })} /></Field>
              </div>); })}
            {dup && <span className="tiny" style={{ color: "var(--bad)" }}>Each variable can only be changed once.</span>}
            {rows.length < Math.min(5, ctl.length) && <Button size="sm" icon={<Plus size={14} />} onClick={() => setRows([...rows, mk(ctl.find((c) => !rows.some((r) => r.variable === c.variable))?.variable)])}>Add intervention</Button>}
            <label className="row small" style={{ gap: 8 }}><input type="checkbox" checked={ensemble} onChange={(e) => setEnsemble(e.target.checked)} />Include uncertainty bands (slower)</label>
            {noChange && <Callout tone="">No change selected yet. Running will reproduce the baseline.</Callout>}
            <Button variant="primary" size="lg" icon={<Play size={16} />} loading={busy} disabled={bad} onClick={run}>{busy ? "Simulating…" : "Run simulation"}</Button>
          </div>
        </Card>
      </div></div>
      <div className="c-8"><div className="col" style={{ gap: 16 }}>
        {busy ? <><Skeleton h={90} /><Skeleton h={320} /></> : err ? <ErrorBlock error={err} onRetry={run} /> : !res ? (
          <Card><div className="empty"><FlaskConical size={30} style={{ color: "var(--violet)" }} /><h3>Ready when you are</h3><p className="muted">Pick a variable, choose how to change it, and run. You will see before-and-after trajectories, target outcomes and downstream effects here.</p></div></Card>
        ) : <Result res={res} labels={labels} view={view} setView={setView} />}
        <Card title="Simulation history" sub="Saved on the server" flush>
          {hist.loading && !hist.data ? <div style={{ padding: 20 }}><CardSkeleton rows={2} /></div> : hist.data?.length ? <div className="table-wrap"><table className="t"><thead><tr><th>Kind</th><th>Summary</th><th>When</th></tr></thead><tbody>{hist.data.slice(0, 8).map((h) => <tr key={h.simulation_id}><td><Badge tone="violet">{kindLabel(h.kind)}</Badge></td><td className="small">{humanize(h.summary, labels)}</td><td className="muted small">{ago(h.created_at)}</td></tr>)}</tbody></table></div> : <div style={{ padding: 20 }} className="small muted">No simulations yet.</div>}
        </Card>
      </div></div>
    </div>
  </>);
}

function Result({ res, labels, view, setView }: { res: WhatIfResult; labels: Record<string, string>; view: string; setView: (v: string) => void }) {
  const o: Outcome = res.outcome, b: Outcome = res.baseline;
  const vars = Object.keys(o.series);
  const v = vars.includes(view) ? view : vars[0];
  const so = o.series[v], sb = b.series[v];
  const lines: Line[] = useMemo(() => !so || !sb ? [] : [
    { id: "obs", label: "Observed", x: so.observed_steps, y: so.observed, color: PALETTE.ink, width: 1.8 },
    { id: "b", label: "Without action", x: sb.steps, y: sb.central, color: PALETTE.warn, dashed: true, lo: sb.lo, hi: sb.hi },
    { id: "o", label: "With intervention", x: so.steps, y: so.central, color: PALETTE.aqua, width: 2.4, lo: so.lo, hi: so.hi },
  ], [so, sb]);
  const dRisk = b.residual_risk - o.residual_risk;
  const hz = (a: string[]) => a.map((t) => humanize(t, labels));
  return (<>
    <div className="grid">
      <div className="c-3"><Stat label="Targets met" value={o.target_met ? "Yes" : "No"} tone={o.target_met ? "ok" : "bad"} hint={`${pct(o.target_probability)} model-estimated`} /></div>
      <div className="c-3"><Stat label="Residual risk" value={pct(o.residual_risk)} tone={dRisk > 0 ? "ok" : "warn"} hint={`was ${pct(b.residual_risk)} without action`} /></div>
      <div className="c-3"><Stat label="Cost" value={fmt(o.cost.total)} hint={o.cost.label} /></div>
      <div className="c-3"><Stat label="Disruption" value={fmt(o.disruption)} hint={o.disruption_note} /></div>
    </div>
    <Card title="Predicted trajectory" sub="Before vs after, with uncertainty" actions={<div style={{ width: 220 }}><Select aria-label="Variable" value={v} onChange={setView} options={vars.map((x) => ({ value: x, label: labels[x] ?? titleCase(x) }))} /></div>}>
      <div className="col" style={{ gap: 10 }}>
        <LineChart ariaLabel={`Trajectory ${v}`} lines={lines} vline={{ x: 0, label: "intervention" }} height={300} xLabel="time steps from now" />
        <div className="row between wrap"><Legend items={[{ label: "Observed", color: PALETTE.ink }, { label: "Without action", color: PALETTE.warn, dashed: true }, { label: "With intervention", color: PALETTE.aqua }]} /><Badge tone={levelTone(o.confidence.level)} dot>{titleCase(o.confidence.level)} confidence</Badge></div>
        <span className="tiny muted">Shaded areas show model uncertainty, not guarantees.</span>
      </div>
    </Card>
    <div className="grid">
      <div className="c-6"><Card title="Target outcomes" flush><div className="table-wrap"><table className="t"><thead><tr><th>Target</th><th className="r">Now</th><th className="r">End (σ)</th><th className="r">Met</th></tr></thead><tbody>{o.targets.map((t) => <tr key={t.variable}><td><b>{labels[t.variable] ?? t.variable}</b></td><td className="r num">{fmt(t.z_now_observed, 1)}</td><td className="r num">{fmt(t.z_end, 1)} <span className="muted tiny">({fmt(t.z_end_lo, 1)} to {fmt(t.z_end_hi, 1)})</span></td><td className="r">{t.met ? <Badge tone="ok" dot>{pct(t.met_probability)}</Badge> : <Badge tone="bad" dot>{pct(t.met_probability)}</Badge>}</td></tr>)}</tbody></table></div></Card></div>
      <div className="c-6"><Card title="Downstream effects" flush>{o.downstream.length ? <div className="table-wrap"><table className="t"><thead><tr><th>Variable</th><th className="r">Baseline</th><th className="r">With change</th><th className="r">Δ</th></tr></thead><tbody>{o.downstream.slice(0, 8).map((x) => <tr key={x.variable}><td>{labels[x.variable] ?? x.variable}<span className="muted tiny"> {x.unit}</span></td><td className="r num">{fmt(x.baseline_end)}</td><td className="r num">{fmt(x.end)}</td><td className="r num">{x.delta > 0 ? "+" : ""}{fmt(x.delta)}</td></tr>)}</tbody></table></div> : <div style={{ padding: 20 }} className="small muted">No downstream variables reported.</div>}</Card></div>
    </div>
    {(o.warnings.length > 0 || !o.safety.ok || o.extrapolation_flag) && <div className="col" style={{ gap: 8 }}>
      {!o.safety.ok && o.safety.violations.map((w, i) => <Callout key={"s" + i} tone="bad">{hz([w])[0]}</Callout>)}
      {o.extrapolation_flag && <Callout tone="warn">This change goes beyond the range seen in the data, so the estimate is an extrapolation.</Callout>}
      {o.warnings.map((w, i) => <Callout key={i} tone="warn">{hz([w])[0]}</Callout>)}</div>}
    <Card title="Why this result" sub="Plain-language explanation from the backend">
      <div className="col" style={{ gap: 4 }}>
        <Accordion title="Summary" defaultOpen><Bullets items={hz(res.explanation.summary)} /></Accordion>
        <Accordion title="Expected improvement"><Bullets items={hz(res.explanation.expected_improvement)} /></Accordion>
        <Accordion title="Causal edges used"><Bullets items={hz(res.explanation.causal_edges_used)} /></Accordion>
        <Accordion title="Uncertainty"><Bullets items={hz(res.explanation.uncertainty)} /></Accordion>
        <Accordion title="Limitations"><Bullets items={hz(res.explanation.limitations)} /></Accordion>
        <span className="tiny muted" style={{ paddingTop: 8 }}>{res.explanation.disclaimer}</span>
      </div>
    </Card>
  </>);
}

export default function Simulation() {
  return <div className="page"><RunGate what="Simulation Studio">{(d, labels) => <Studio d={d} labels={labels} />}</RunGate></div>;
}
