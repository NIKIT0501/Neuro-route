import { useState } from "react";
import { Sparkles, Scale } from "lucide-react";
import { api } from "../api/client";
import type { ComparisonResult, Dashboard, OptimizationResult } from "../api/types";
import { Accordion, Badge, Bullets, Button, Callout, Card, ErrorBlock, PageHead, Stat, levelTone, useToast } from "../components/ui";
import { BarList, PALETTE } from "../components/charts";
import { RunGate } from "../components/RunContext";
import { IncidentSelect } from "../components/IncidentSelect";
import { useSelection } from "../store/selection";
import { fmt, pct, titleCase } from "../lib/hooks";
import { humanize, kindLabel } from "../lib/text";

function View({ d, labels }: { d: Dashboard; labels: Record<string, string> }) {
  const sel = useSelection(), toast = useToast();
  const inc = d.overview.selected_incident_id;
  const [opt, setOpt] = useState<OptimizationResult | null>(null), [cmp, setCmp] = useState<ComparisonResult | null>(null);
  const [busy, setBusy] = useState<"opt" | "cmp" | null>(null), [err, setErr] = useState<Error | null>(null);
  const available = d.what_if.available && d.what_if.controllable.length > 0;

  const runOpt = async () => { setBusy("opt"); setErr(null); try { const r = await api.optimize(sel.causalRunId!, inc); setOpt(r); toast("ok", "Optimisation finished"); } catch (e) { setErr(e as Error); } finally { setBusy(null); } };
  const runCmp = async () => { setBusy("cmp"); setErr(null); try { setCmp(await api.compare(sel.causalRunId!, { incident_id: inc, include_combined: true, include_optimized: true })); toast("ok", "Comparison ready"); } catch (e) { setErr(e as Error); } finally { setBusy(null); } };

  const r = opt?.result, best = r?.selected;
  const hz = (a: string[]) => a.map((t) => humanize(t, labels));
  return (<>
    <PageHead eyebrow="Act" title="Interventions" text="The optimiser searches allowed changes for the smallest, cheapest one that brings targets back in range. Everything is a model estimate to review, not a command to execute." actions={<IncidentSelect incidents={d.overview.incidents} labels={labels} />} />
    {!available && <Callout tone="warn">{d.what_if.reason ?? "No controllable variable is available for this run."}</Callout>}
    <div className="col" style={{ gap: 16 }}>
      <div className="row wrap">
        <Button variant="primary" icon={<Sparkles size={15} />} loading={busy === "opt"} disabled={!available || !!busy} onClick={runOpt}>{opt ? "Re-run optimiser" : "Find best intervention"}</Button>
        <Button icon={<Scale size={15} />} loading={busy === "cmp"} disabled={!available || !!busy} onClick={runCmp}>Compare options</Button>
      </div>
      {err && <ErrorBlock error={err} />}

      {r && (r.status !== "ok" && !best ? <Callout tone="warn">The optimiser found no acceptable change (status: {r.status}).{r.infeasibility.length > 0 && <Bullets items={r.infeasibility.map((t) => humanize(t, labels))} />}</Callout> : best && (
        <div className="grid">
          <div className="c-8"><Card title="Recommended intervention" sub={`Status: ${titleCase(r.status)} · ${r.n_evaluated} candidates evaluated`} actions={<Badge tone={levelTone(best.confidence.level)} dot>{titleCase(best.confidence.level)} confidence</Badge>}>
            <div className="col" style={{ gap: 14 }}>
              {best.interventions.map((i) => <div key={i.variable} className="rec">
                <div><b>{labels[i.variable] ?? titleCase(i.variable)}</b> <span className="muted small">{i.role}</span><div className="small muted">{titleCase(i.direction)} from {fmt(i.current_value)} to <b className="num" style={{ color: "var(--ink)" }}>{fmt(i.proposed_value)}</b> {i.unit} ({i.change > 0 ? "+" : ""}{fmt(i.change)})</div></div>
                <div className="tiny muted">Allowed range {i.allowed_range.map((x) => fmt(x)).join(" to ")} · {i.cost_label}</div>
                {i.expected_effects.slice(0, 3).map((e, k) => <div key={k} className="tiny muted">Expected to {e.sign} {labels[e.variable] ?? e.variable} via {e.path.map((p) => labels[p] ?? p).join(" → ")}</div>)}
                {i.safety_constraints.length > 0 && <div className="tiny muted">Safety: {i.safety_constraints.join("; ")}</div>}
              </div>)}
              {r.smallest_effective && <Callout tone="blue">Smallest effective change: {r.smallest_effective.interventions.map((i) => `${labels[i.variable] ?? i.variable}: ${i.direction} by ${fmt(i.selected_move)}${i.point_model_minimum_move != null ? ` (point-model minimum ${fmt(i.point_model_minimum_move)})` : ""}`).join(", ")}. {humanize(r.smallest_effective.note, labels)}</Callout>}
              {best.warnings.map((w, i) => <Callout key={i} tone="warn">{humanize(w, labels)}</Callout>)}
            </div></Card></div>
          <div className="c-4"><div className="col" style={{ gap: 16 }}>
            <Stat label="Targets met" value={best.target_met ? "Yes" : "No"} tone={best.target_met ? "ok" : "bad"} hint={`${pct(best.target_probability)} model-estimated`} />
            <Stat label="Residual risk" value={pct(best.residual_risk)} hint={`was ${pct(r.baseline.residual_risk)} with no action`} tone="ok" />
            <Stat label="Cost / disruption" value={fmt(best.cost.total)} hint={`${best.cost.label} · disruption ${fmt(best.disruption)}`} />
          </div></div>
        </div>))}

      {opt && <Card title="Why this recommendation"><div className="col" style={{ gap: 4 }}>
        <Accordion title="Why selected" defaultOpen><Bullets items={hz(opt.explanation.why_selected)} /></Accordion>
        <Accordion title="Why not the alternatives"><Bullets items={hz(opt.explanation.why_not_alternatives)} /></Accordion>
        <Accordion title="Supporting causal evidence"><Bullets items={hz(opt.explanation.causal_edges_used)} /></Accordion>
        <Accordion title="Constraints"><Bullets items={hz(opt.explanation.constraints)} /></Accordion>
        <Accordion title="Uncertainty and limitations"><Bullets items={hz([...opt.explanation.uncertainty, ...opt.explanation.limitations])} /></Accordion>
        <span className="tiny muted" style={{ paddingTop: 8 }}>{opt.explanation.disclaimer}</span></div></Card>}

      {cmp && <Card title="Option comparison" sub={cmp.best ? `Recommended: ${kindLabel(cmp.best)}` : undefined} flush>
        <div className="table-wrap"><table className="t"><thead><tr><th>Option</th><th>Kind</th><th className="r">Targets met</th><th className="r">Residual risk</th><th className="r">Cost</th><th className="r">Disruption</th><th>Safety</th><th>Confidence</th></tr></thead><tbody>
          {cmp.rows.map((x) => <tr key={x.name} style={x.name === cmp.best ? { background: "var(--blue-50)" } : undefined}><td><b>{kindLabel(x.name)}</b></td><td>{kindLabel(x.kind)}</td><td className="r num">{pct(x.target_probability)}</td><td className="r num">{pct(x.residual_risk)}</td><td className="r num">{fmt(x.cost)}</td><td className="r num">{fmt(x.disruption)}</td><td>{x.safety_ok ? <Badge tone="ok" dot>OK</Badge> : <Badge tone="bad" dot>Violation</Badge>}</td><td><Badge tone={levelTone(x.confidence)}>{titleCase(x.confidence)}</Badge></td></tr>)}</tbody></table></div>
        {cmp.rows.length > 1 && <div style={{ padding: "16px 20px" }}><div className="small muted" style={{ marginBottom: 8 }}>Residual risk by option (lower is better)</div><BarList items={cmp.rows.map((x) => ({ label: kindLabel(x.name), value: x.residual_risk, hint: pct(x.residual_risk), color: x.name === cmp.best ? PALETTE.ok : PALETTE.blue }))} max={1} /></div>}
        {cmp.skipped.length > 0 && <div style={{ padding: "0 20px 16px" }}><Callout tone="warn">Skipped: {cmp.skipped.map((s) => `${s.name ?? "option"} (${s.reason ?? "unknown"})`).join("; ")}</Callout></div>}
      </Card>}
      {!opt && !cmp && !err && <Card><div className="empty"><Sparkles size={28} style={{ color: "var(--blue)" }} /><h3>No recommendation yet</h3><p className="muted">Run the optimiser to get a suggested change, or compare it against doing nothing and a combined option.</p></div></Card>}
    </div>
  </>);
}

export default function Interventions() {
  return <div className="page"><RunGate what="Interventions">{(d, labels) => <View d={d} labels={labels} />}</RunGate></div>;
}
