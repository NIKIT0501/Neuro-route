"""Frontend-ready graph JSON: nodes, edges, root-cause highlighting, downstream impact, anomaly overlays, filters."""

from typing import Any

from pydantic import BaseModel

from app.causal.graph import CausalEdge, CausalNode
from app.causal.rootcause import Incident


class NodeView(BaseModel):
    id: str
    label: str
    unit: str
    role: str
    component: str
    exogenous: bool
    anomaly: dict[str, Any]
    root_cause: dict[str, Any] | None
    downstream_impact: bool
    explained_effect: bool


class EdgeView(BaseModel):
    id: str
    source: str
    target: str
    direction: str
    lag: int
    contemporaneous: bool
    sign: str
    weight: float
    confidence: float
    status: str
    style: str  # 'solid' | 'dashed' (tentative) | 'dotted' (undirected)
    on_root_path: bool
    evidence: list[str]


class GraphView(BaseModel):
    run_id: str
    nodes: list[NodeView]
    edges: list[EdgeView]
    filters: dict[str, Any]
    selected_incident: str | None
    legend: dict[str, str]
    n_edges_total: int
    n_edges_shown: int


LEGEND = {
    "solid": "supported edge (stable under resampling)",
    "dashed": "tentative edge (less stable; treat with caution)",
    "dotted": "undirected same-time link (cannot be oriented from time order)",
    "root_cause": "hypothesised root cause (ranked, not proven)",
    "downstream_impact": "downstream of a hypothesised root cause in the discovered graph",
    "explained_effect": "anomalous, but consistent with what its discovered causes predict",
}


def build_view(run_id: str, nodes: list[CausalNode], edges: list[CausalEdge], incidents: list[Incident],
               overlay: dict[str, dict[str, Any]], *, min_confidence: float, status: str | None,
               variables: list[str] | None, only_anomalous: bool, include_contemporaneous: bool,
               incident_id: str | None, max_lag: int | None) -> GraphView:
    chosen = [i for i in incidents if incident_id is None or i.id == incident_id]
    roots: dict[str, dict[str, Any]] = {}
    impacted: set[str] = set()
    root_edges: set[tuple[str, str]] = set()
    explained: set[str] = set()
    for inc in chosen:
        explained |= set(inc.explained_variables)
        for h in inc.hypotheses[:1]:  # highlight the leading hypothesis of each incident
            roots.setdefault(h.root_variable, {"incident_id": inc.id, "rank": h.rank, "confidence": h.confidence,
                                              "score": h.score})
            for d in h.downstream:
                impacted.add(d.variable)
                root_edges |= {(a, b) for a, b in zip(d.path, d.path[1:])}
    anomalous = {v for v, o in overlay.items() if o.get("count", 0) > 0}
    shown: list[CausalEdge] = []
    for e in edges:
        if e.confidence < min_confidence or (status and e.status != status):
            continue
        if e.contemporaneous and not include_contemporaneous:
            continue
        if max_lag is not None and e.lag > max_lag:
            continue
        if variables and not (e.source in variables and e.target in variables):
            continue
        if only_anomalous and not (e.source in anomalous and e.target in anomalous):
            continue
        shown.append(e)
    keep = set(variables) if variables else {n.id for n in nodes}
    if only_anomalous:
        keep &= anomalous
    node_views = [
        NodeView(id=n.id, label=n.label, unit=n.unit, role=n.role, component=n.component, exogenous=n.exogenous,
                 anomaly=overlay.get(n.id, {"status": "normal", "count": 0, "max_severity": None, "incident_ids": []}),
                 root_cause=roots.get(n.id), downstream_impact=n.id in impacted and n.id not in roots,
                 explained_effect=n.id in explained and n.id not in roots)
        for n in nodes if n.id in keep]
    edge_views = [
        EdgeView(id=e.id, source=e.source, target=e.target, direction=e.direction, lag=e.lag,
                 contemporaneous=e.contemporaneous, sign=e.sign, weight=e.strength, confidence=e.confidence,
                 status=e.status, style="dotted" if e.contemporaneous else ("solid" if e.status == "supported" else "dashed"),
                 on_root_path=(e.source, e.target) in root_edges, evidence=e.evidence)
        for e in shown]
    return GraphView(
        run_id=run_id, nodes=node_views, edges=edge_views, selected_incident=incident_id, legend=LEGEND,
        filters={"min_confidence": min_confidence, "status": status, "variables": variables,
                 "only_anomalous": only_anomalous, "include_contemporaneous": include_contemporaneous,
                 "max_lag": max_lag},
        n_edges_total=len(edges), n_edges_shown=len(edge_views))
