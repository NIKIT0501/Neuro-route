import { Fragment, useState } from "react";
import { ArrowRight, Crosshair, FlaskConical } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { Dashboard, Hypothesis, RootCauseIncident } from "../api/types";
import { Accordion, Badge, Bullets, Callout, Card, ErrorBlock, PageHead, SeverityBadge, Skeleton, levelTone, cx } from "../components/ui";
import { PALETTE, Ring } from "../components/charts";
import { RunGate } from "../components/RunContext";
import { IncidentSelect } from "../components/IncidentSelect";
import { useSelection } from "../store/selection";
import { fmt, pct, titleCase, useAsync, when } from "../lib/hooks";
import { detectorLabel } from "../lib/text";

const COMP: Record<string, string> = { mechanism_shift: "Mechanism shift", onset_precedence: "Onset precedence", downstream_coverage: "Downstream coverage" };

function Pathways({ h, labels }: { h: Hypothesis; labels: Record<string, string> }) {
  if (!h.downstream.length) return <span className="small muted">No downstream variables are linked to this hypothesis.</span>;
  return (
    <div className="col" style={{ gap: 10 }}>{h.downstream.map((d, i) => {
      const path = (d.path as string[] | undefined) ?? [], last = d.variable as string, conf = d.path_confidence as number | undefined, ok = d.temporally_consistent as boolean | undefined;
      const chain = [...path, last].filter((v, k, a) => a.indexOf(v) === k);
      return (
        <div key={i} className="pathway">
          <div className="row wrap" style={{ gap: 6 }}>{chain.map((v, k) => <span key={v} className="row" style={{ gap: 6 }}><span className={cx("pnode", k === 0 && "root", k === chain.length - 1 && "end")}>{labels[v] ?? titleCase(v)}</span>{k < chain.length - 1 && <ArrowRight size={14} className="muted" />}</span>)}</div>
          <div className="row small muted" style={{ gap: 12, marginTop: 6 }}><span>{d.total_lag_steps as number} step lag</span>{conf != null && <span>path confidence {pct(conf)}</span>}{ok != null && <Badge tone={ok ? "ok" : "warn"}>{ok ? "Timing consistent" : "Timing inconsistent"}</Badge>}</div>
        </div>
      );
    })}</div>
  );
}

function HypothesisCard({ h, labels, top }: { h: Hypothesis; labels: Record<string, string>; top: boolean }) {
  const [open, setOpen] = useState(top);
  return (
    <Card hover className={top ? "hyp top" : "hyp"}>
      <button className="hyp-head" onClick={() => setOpen(!open)} aria-expanded={open}>
        <span className="rank">{h.rank}</span>
        <div className="grow" style={{ textAlign: "left" }}><div className="row" style={{ gap: 8 }}><b style={{ fontSize: 16 }}>{h.label}</b>{top && <Badge tone="violet" dot>Leading hypothesis</Badge>}</div><div className="tiny muted mono">{h.root_variable}</div></div>
        <div className="hyp-metrics"><div><div className="tiny muted">Ranking score</div><b className="num">{h.score.toFixed(2)}</b></div><div><div className="tiny muted">Evidence index</div><b className="num">{pct(h.confidence)}</b></div></div>
        <Ring value={h.confidence} size={46} stroke={5} color={top ? PALETTE.violet : PALETTE.blue}><span /></Ring>
      </button>
      {open && (
        <div className="hyp-body">
          <p>{h.explanation}</p>
          <div className="grid" style={{ marginTop: 16 }}>
            <div className="c-6"><div className="eyebrow" style={{ marginBottom: 10 }}>Why it ranks here</div>
              <div className="col" style={{ gap: 10 }}>{Object.entries(h.components).map(([k, v]) => <div key={k}><div className="row between small"><span>{COMP[k] ?? titleCase(k)}</span><b className="num">{v.toFixed(2)}</b></div><div className="bar" style={{ marginTop: 4 }}><i style={{ width: `${v * 100}%` }} /></div></div>)}</div>
              <dl className="kv" style={{ marginTop: 14 }}><dt>Mechanism shift</dt><dd className="num">{h.mechanism_shift_z != null ? `${fmt(h.mechanism_shift_z, 1)} robust SD` : "n/a"}</dd><dt>Onset</dt><dd>{when(h.onset_at)}</dd></dl></div>
            <div className="c-6"><div className="eyebrow" style={{ marginBottom: 10 }}>Causal pathways to affected variables</div><Pathways h={h} labels={labels} /></div>
          </div>
          <div style={{ marginTop: 14 }}>
            <Accordion title={`Temporal evidence (${h.temporal_evidence.length})`}><Bullets items={h.temporal_evidence} /></Accordion>
            <Accordion title={`Graph evidence (${new Set(h.graph_evidence).size})`}><Bullets items={[...new Set(h.graph_evidence)]} /></Accordion>
            <Accordion title={`Supporting anomalies (${h.supporting_anomalies.length})`}><div className="col" style={{ gap: 6 }}>{(h.supporting_anomalies as { id: number; method: string; severity: string; variable: string; anomaly_type: string }[]).map((a) => <div key={a.id} className="row small" style={{ gap: 8 }}><SeverityBadge s={a.severity} /><span>{labels[a.variable] ?? titleCase(a.variable)}</span><span className="muted">{titleCase(a.anomaly_type)} · {detectorLabel(a.method)}</span></div>)}</div></Accordion>
            {h.uncertainty.length > 0 && <Accordion title="Uncertainty and alternatives"><Bullets items={h.uncertainty} /></Accordion>}
          </div>
        </div>
      )}
    </Card>
  );
}

function RootCauseView({ d, labels }: { d: Dashboard; labels: Record<string, string> }) {
  const sel = useSelection();
  const rc = useAsync(() => api.rootCauses(sel.causalRunId!), [sel.causalRunId]);
  const inc: RootCauseIncident | undefined = rc.data?.items.find((i) => i.id === (sel.incidentId ?? d.overview.selected_incident_id)) ?? rc.data?.items[0];
  const rel = d.explanation.reliability;
  const ties = inc && inc.hypotheses.length > 1 && inc.hypotheses[0].score === inc.hypotheses[1].score;
  return (<>
    <PageHead eyebrow="Analyse" title="Root Cause Analysis" text="Ranked hypotheses for each incident, with the evidence for and against. These are explanations consistent with the data under stated assumptions, not proven causes." actions={<IncidentSelect incidents={d.overview.incidents} labels={labels} />} />
    {rc.loading && !rc.data ? <div className="col"><Skeleton h={90} /><Skeleton h={90} /></div> : rc.error ? <ErrorBlock error={rc.error} onRetry={rc.reload} /> : inc && (
      <div className="grid">
        <div className="c-8"><div className="col">
          <Card title={`${titleCase(inc.id)} · ${titleCase(inc.kind)}`} sub={`${when(inc.start)} to ${when(inc.end)} · ${inc.n_anomalies} anomalies`} actions={<SeverityBadge s={inc.max_severity} />}>
            <div className="row wrap" style={{ gap: 6 }}><span className="small muted">Affected:</span>{inc.anomalous_variables.map((v) => <span key={v} className="chip">{labels[v] ?? titleCase(v)}</span>)}{inc.explained_variables.length > 0 && <><span className="small muted" style={{ marginLeft: 6 }}>Explained as knock-on:</span>{inc.explained_variables.map((v) => <span key={v} className="chip">{labels[v] ?? titleCase(v)}</span>)}</>}</div>
            {inc.note && <div style={{ marginTop: 12 }}><Callout tone="warn">{inc.note}</Callout></div>}
          </Card>
          {ties && <Callout tone="warn">The top hypotheses share the same ranking score, so their order is not decisive. Compare their evidence index and pathways before acting.</Callout>}
          {inc.hypotheses.length ? inc.hypotheses.map((h, i) => <HypothesisCard key={h.root_variable} h={h} labels={labels} top={i === 0} />) : <Card><span className="muted">No root-cause hypothesis was produced for this incident.</span></Card>}
        </div></div>
        <div className="c-4"><div className="col">
          <Card title="Can we trust this?" sub="Evidence index by stage, weakest link wins">
            {rel ? <div className="col" style={{ gap: 12 }}>
              <div className="row between"><span>Overall</span><Badge tone={levelTone(rel.overall)} dot>{titleCase(rel.overall)}</Badge></div>
              {Object.entries(rel.components).map(([k, c]) => <div key={k}><div className="row between small"><span>{titleCase(k)}</span><Badge tone={levelTone(c.level)}>{titleCase(String(c.level ?? ""))}</Badge></div><div className="bar" style={{ marginTop: 5 }}><i style={{ width: pct(c.score as number) }} /></div></div>)}
              <p className="tiny muted">{rel.method_note}</p>
              {rel.warnings.map((w, i) => <Callout key={i} tone="warn">{w}</Callout>)}
            </div> : <span className="muted small">No reliability breakdown for this incident.</span>}
          </Card>
          <Card title="Ranking method"><p className="small muted">{rc.data?.method_note}</p><dl className="kv" style={{ marginTop: 10 }}>{Object.entries(rc.data?.weights ?? {}).map(([k, v]) => <Fragment key={k}><dt>{COMP[k] ?? titleCase(k)}</dt><dd className="num">weight {v}</dd></Fragment>)}</dl></Card>
          <Card><div className="col" style={{ gap: 10 }}><div className="row" style={{ gap: 8 }}><Crosshair size={16} style={{ color: "var(--violet)" }} /><b>Next step</b></div><p className="small muted">Test whether acting on the leading hypothesis would actually fix the incident.</p><Link to="/simulation" className="row" style={{ fontWeight: 600, gap: 6 }}><FlaskConical size={15} />Open Simulation Studio <ArrowRight size={14} /></Link></div></Card>
        </div></div>
      </div>)}
  </>);
}

export default function RootCause() {
  return <div className="page"><RunGate what="Root cause analysis">{(d, labels) => <RootCauseView d={d} labels={labels} />}</RunGate></div>;
}
