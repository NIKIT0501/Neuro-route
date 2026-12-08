import { useMemo, useState } from "react";
import { ArrowRight, Crosshair, Network } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { Dashboard, GraphEdge, GraphNode } from "../api/types";
import { Accordion, Badge, Bullets, Button, Callout, Card, CardSkeleton, ErrorBlock, PageHead, SeverityBadge, Select, Slider, Switch } from "../components/ui";
import { CausalFlow } from "../components/graph/CausalFlow";
import { RunGate } from "../components/RunContext";
import { IncidentSelect } from "../components/IncidentSelect";
import { useSelection } from "../store/selection";
import { fmt, pct, titleCase, useAsync } from "../lib/hooks";

function NodePanel({ node, labels, onEdge }: { node: GraphNode; labels: Record<string, string>; onEdge: (id: string) => void }) {
  const sel = useSelection();
  const rel = useAsync(() => api.variable(sel.causalRunId!, node.id), [node.id, sel.causalRunId]);
  const r = rel.data;
  return (
    <div className="col" style={{ gap: 14 }}>
      <div><div className="eyebrow">Variable</div><h2 style={{ fontSize: 18, marginTop: 4 }}>{node.label}</h2><div className="tiny muted mono">{node.unit}</div></div>
      <div className="row wrap" style={{ gap: 6 }}>{node.root_cause && <Badge tone="violet" dot>Hypothesised root cause</Badge>}{node.downstream_impact && <Badge tone="blue">Downstream of root</Badge>}{node.exogenous && <Badge>Exogenous input</Badge>}<Badge>{titleCase(node.role)}</Badge><SeverityBadge s={node.anomaly?.max_severity} /></div>
      {rel.loading && !r ? <CardSkeleton rows={3} /> : rel.error ? <ErrorBlock error={rel.error} onRetry={rel.reload} /> : r && (<>
        <dl className="kv"><dt>Component</dt><dd>{titleCase(r.node.component)}</dd><dt>Causes (parents)</dt><dd>{r.node.n_parents}</dd><dt>Effects (children)</dt><dd>{r.node.n_children}</dd><dt>Autocorrelation</dt><dd className="num">{fmt(r.node.autocorrelation)}</dd><dt>Anomalies</dt><dd>{r.anomaly.count}</dd></dl>
        <div><div className="eyebrow" style={{ marginBottom: 6 }}>Direct causes</div>{r.parents.length ? r.parents.map((p) => <button key={p.id} className="rel" onClick={() => onEdge(p.id)}><span>{labels[p.source] ?? p.source}</span><span className="muted tiny">{p.sign} lag {p.lag} · {pct(p.confidence)}</span></button>) : <span className="small muted">None found. This variable looks exogenous.</span>}</div>
        <div><div className="eyebrow" style={{ marginBottom: 6 }}>Direct effects</div>{r.children.length ? r.children.map((p) => <button key={p.id} className="rel" onClick={() => onEdge(p.id)}><span>{labels[p.target] ?? p.target}</span><span className="muted tiny">{p.sign} lag {p.lag} · {pct(p.confidence)}</span></button>) : <span className="small muted">None found.</span>}</div>
        {r.descendants.length > 0 && <div><div className="eyebrow" style={{ marginBottom: 6 }}>Everything downstream</div><div className="row wrap" style={{ gap: 6 }}>{r.descendants.map((x) => <span key={x.variable} className="chip">{labels[x.variable] ?? x.variable}<span className="muted tiny">{x.total_lag_steps} steps</span></span>)}</div></div>}
      </>)}
    </div>
  );
}

function EdgePanel({ edge, labels }: { edge: GraphEdge; labels: Record<string, string> }) {
  const sel = useSelection();
  const ev = useAsync(() => api.edge(sel.causalRunId!, edge.source, edge.target), [edge.id, sel.causalRunId]);
  const e = ev.data?.edge;
  return (
    <div className="col" style={{ gap: 14 }}>
      <div><div className="eyebrow">Relationship</div><h2 style={{ fontSize: 16, marginTop: 4, lineHeight: 1.3 }}>{labels[edge.source] ?? edge.source} <ArrowRight size={14} style={{ verticalAlign: "-2px" }} /> {labels[edge.target] ?? edge.target}</h2></div>
      <div className="row wrap" style={{ gap: 6 }}><Badge tone={edge.status === "supported" ? "ok" : "warn"} dot>{titleCase(edge.status)}</Badge><Badge>{edge.sign === "+" ? "Raises target" : edge.sign === "-" ? "Lowers target" : "Mixed"}</Badge><Badge>{edge.contemporaneous ? "Same time" : `Lag ${edge.lag} step${edge.lag === 1 ? "" : "s"}`}</Badge></div>
      <div className="row" style={{ gap: 14 }}><div className="grow"><div className="tiny muted">Confidence</div><div className="bar" style={{ margin: "6px 0 4px" }}><i style={{ width: pct(edge.confidence) }} /></div><b className="num">{pct(edge.confidence)}</b></div><div className="grow"><div className="tiny muted">Strength</div><b className="num" style={{ fontSize: 20 }}>{fmt(edge.weight)}</b></div></div>
      {ev.loading && !e ? <CardSkeleton rows={2} /> : ev.error ? <ErrorBlock error={ev.error} onRetry={ev.reload} /> : ev.data && e && (<>
        <Callout>{ev.data.interpretation}</Callout>
        <dl className="kv"><dt>Partial correlation</dt><dd className="num">{fmt(e.partial_correlation, 3)}</dd><dt>p-value</dt><dd className="num">{e.p_value < 0.001 ? "< 0.001" : fmt(e.p_value, 3)}</dd><dt>Lag stability</dt><dd className="num">{pct(e.lag_confidence)}</dd><dt>Method</dt><dd>{e.method}</dd></dl>
        {ev.data.used_in_hypotheses.length > 0 && <div><div className="eyebrow" style={{ marginBottom: 6 }}>Used as evidence in</div>{ev.data.used_in_hypotheses.map((h, i) => <div key={i} className="small">{titleCase(h.incident_id)}: rank {h.rank} hypothesis, {labels[h.root_variable] ?? h.root_variable}</div>)}</div>}
        <Accordion title="Statistical evidence"><Bullets items={e.evidence} /></Accordion>
        <div className="tiny muted">{e.causal_claim}</div>
      </>)}
    </div>
  );
}

export default function Causal() {
  return <div className="page"><RunGate what="Causal discovery">{(d, labels) => <CausalView d={d} labels={labels} />}</RunGate></div>;
}

function CausalView({ d, labels }: { d: Dashboard; labels: Record<string, string> }) {
  const [minConf, setMinConf] = useState(0), [status, setStatus] = useState("all"), [same, setSame] = useState(true), [onlyAnom, setOnlyAnom] = useState(false), [rootHl, setRootHl] = useState(true), [labelsOn, setLabelsOn] = useState(true);
  const [selNode, setSelNode] = useState<string | null>(null), [selEdge, setSelEdge] = useState<string | null>(null);
  const g = d.causal_graph;
  const nodes = useMemoNodes(g.nodes, g.edges, { minConf, status, same, onlyAnom });
  const edges = nodes.edges, shownIds = new Set(nodes.nodes.map((n) => n.id));
  const edge = edges.find((e) => e.id === selEdge) ?? null, node = g.nodes.find((n) => n.id === selNode) ?? null;
  const pickEdgeById = (id: string) => { const e = g.edges.find((x) => x.id === id); if (e) { setSelEdge(e.id); setSelNode(null); } };
  return (<>
          <PageHead eyebrow="Analyse" title="Causal Discovery" text="The lagged, directed cause-and-effect structure found in your data. Arrows mean the source helps predict the target after accounting for other variables, which is evidence of a cause under stated assumptions, not proof."
            actions={<IncidentSelect incidents={d.overview.incidents} labels={labels} />} />
          <div className="grid">
            <div className="c-9"><Card title="Causal graph" sub={`${edges.length} of ${g.n_edges_total} relationships shown · drag to pan, scroll to zoom, click a node or an edge`} flush>
              <div className="filters">
                <div className="field" style={{ minWidth: 170 }}><label>Minimum confidence · {pct(minConf)}</label><Slider label="Minimum confidence" value={minConf} min={0} max={1} step={0.05} onChange={setMinConf} /></div>
                <div className="field" style={{ width: 150 }}><label>Status</label><Select aria-label="Edge status" value={status} onChange={setStatus} options={[{ value: "all", label: "All edges" }, { value: "supported", label: "Supported" }, { value: "tentative", label: "Tentative" }]} /></div>
                {([["Same-time links", same, setSame], ["Only anomalous", onlyAnom, setOnlyAnom], ["Highlight root cause", rootHl, setRootHl], ["Edge labels", labelsOn, setLabelsOn]] as const).map(([l, v, f]) => <label key={l} className="row small" style={{ gap: 8 }}><Switch on={v} onChange={f} label={l} />{l}</label>)}
              </div>
              {nodes.nodes.length ? <div style={{ padding: "0 20px 20px" }}><CausalFlow nodes={nodes.nodes} edges={edges} selectedNode={selNode} selectedEdge={selEdge} onNode={(id) => { setSelNode(id); setSelEdge(null); }} onEdge={(e) => { setSelEdge(e.id); setSelNode(null); }} onClear={() => { setSelNode(null); setSelEdge(null); }} edgeLabels={labelsOn} highlightRoot={rootHl} height={620} /></div>
                : <div style={{ padding: 24 }}><Callout tone="warn">No relationships match these filters. Lower the minimum confidence or switch off “Only anomalous”.</Callout></div>}
              <div className="legend-row"><div className="legend"><span className="row" style={{ gap: 6 }}><i className="sw" style={{ background: "var(--grad)", width: 14, height: 14, borderRadius: 4 }} />Root cause</span><span className="row" style={{ gap: 6 }}><i className="sw" style={{ background: "var(--blue-50)", border: "1px solid var(--blue)", width: 14, height: 14, borderRadius: 4 }} />Downstream</span><span className="row" style={{ gap: 6 }}><i className="sw" style={{ border: "1px dashed var(--border-strong)", width: 14, height: 14, borderRadius: 4 }} />Exogenous input</span><span>Solid edge: supported</span><span>Dashed: tentative</span><span>Dotted: same-time link</span><span>Purple edge: root-cause path</span></div></div>
            </Card></div>
            <div className="c-3"><Card title="Details" sub={node || edge ? undefined : "Select a variable or a relationship"}>
              {edge ? <EdgePanel edge={edge} labels={labels} /> : node && shownIds.has(node.id) ? <NodePanel node={node} labels={labels} onEdge={pickEdgeById} />
                : <div className="col" style={{ gap: 12 }}><div style={{ display: "grid", placeItems: "center", padding: "18px 0" }}><span className="l-ico" style={{ background: "var(--blue-50)", color: "var(--blue)", boxShadow: "none" }}><Network size={20} /></span></div>
                  <p className="small muted">Click a variable to see its direct causes, effects and everything downstream. Click an arrow to see the statistical evidence behind it.</p>
                  <Link to="/root-cause"><Button size="sm" icon={<Crosshair size={14} />}>See ranked root causes</Button></Link></div>}
            </Card></div>
          </div></>);
}

function useMemoNodes(nodes: GraphNode[], edges: GraphEdge[], f: { minConf: number; status: string; same: boolean; onlyAnom: boolean }) {
  return useMemo(() => {
    const an = new Set(nodes.filter((n) => n.anomaly?.count > 0 || n.root_cause).map((n) => n.id));
    const es = edges.filter((e) => e.confidence >= f.minConf && (f.status === "all" || e.status === f.status) && (f.same || !e.contemporaneous) && (!f.onlyAnom || (an.has(e.source) && an.has(e.target))));
    const used = new Set<string>(); es.forEach((e) => { used.add(e.source); used.add(e.target); });
    return { edges: es, nodes: nodes.filter((n) => (f.onlyAnom ? an.has(n.id) : f.minConf > 0 || f.status !== "all" || !f.same ? used.has(n.id) || n.root_cause : true)) };
  }, [nodes, edges, f.minConf, f.status, f.same, f.onlyAnom]);
}
