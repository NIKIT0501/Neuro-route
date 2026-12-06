"""Causal service: orchestrates Phase 3 outputs -> discovery -> root-cause ranking -> evaluation -> persistence.

Inference never sees labels or the ground truth; the ground truth is read only in `_evaluate`, afterwards.
"""

import logging
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import select

from app.anomaly.config import AnomalyConfig
from app.anomaly.engine import AnomalyEngine
from app.anomaly.results import Anomaly, AnomalyReport
from app.causal.baseline import baseline_mask
from app.causal.config import CausalConfig
from app.causal.discovery import DiscoveryError, discover
from app.causal.evaluation import CausalEvaluation, evaluate_all
from app.causal.graph import CausalEdge, CausalGraph
from app.causal.rootcause import Incident, RootCauseReport, rank_root_causes
from app.causal.viz import GraphView, build_view
from app.core.errors import BadRequestError, NotFoundError
from app.models.orm import CausalRun
from app.schemas.anomaly import DetectRequest
from app.schemas.causal import (
    CausalRunDetail,
    CausalRunList,
    CausalRunOut,
    CausalRunRequest,
    EdgeEvidence,
    EdgePage,
    PathInfo,
    RootCausePage,
    VariableRelations,
)
from app.services.anomaly_service import AnomalyService

logger = logging.getLogger(__name__)
EDGE_SORTS = ("confidence", "strength", "lag")


class CausalService:
    def __init__(self, anomalies: AnomalyService) -> None:
        self.anomalies = anomalies
        self.datasets = anomalies.datasets
        self.storage = anomalies.storage
        self.session_factory = anomalies.session_factory

    # --------------------------------------------------------------------------------- run
    def run(self, dataset_id: str, request: CausalRunRequest) -> CausalRunDetail:
        frame, _features, _labels, _step = self.anomalies._load(dataset_id)  # labels are NOT used for inference
        cfg = request.config
        full_frame = frame
        if cfg.variables:
            unknown = [v for v in cfg.variables if v not in frame.columns]
            if unknown:
                raise BadRequestError(f"Unknown variables {unknown}. Available: {list(frame.columns)}.")
            frame = frame[cfg.variables]
        anomaly_run_id, report, a_cfg = self._anomaly_inputs(dataset_id, request.anomaly_run_id)

        engine = AnomalyEngine(a_cfg)
        try:
            engine.fit(full_frame)
        except ValueError as exc:
            raise BadRequestError(str(exc)) from exc
        guard = engine.context.out_of_context(full_frame).to_numpy()
        index = pd.DatetimeIndex(frame.index)
        mask = baseline_mask(index, report.anomalies, guard, cfg.baseline_pad_steps)

        try:
            graph = discover(frame, mask, cfg)
            roots = rank_root_causes(frame, graph, report.anomalies, mask, cfg)
        except (DiscoveryError, ValueError) as exc:
            raise BadRequestError(str(exc)) from exc

        evaluation = self._evaluate(dataset_id, frame, mask, graph, roots, report.anomalies, cfg) if request.evaluate else None
        run_id = self.storage.new_causal_run_id()
        overlay = self._overlay(report.anomalies, roots)
        payload = {"graph": graph.model_dump(mode="json"), "root_causes": roots.model_dump(mode="json"),
                   "evaluation": evaluation.model_dump(mode="json") if evaluation else None,
                   "overlay": overlay, "config": cfg.model_dump(mode="json"), "anomaly_run_id": anomaly_run_id}
        self.storage.write_causal(run_id, payload)
        created = datetime.now(timezone.utc).replace(tzinfo=None)
        with self.session_factory.begin() as session:
            session.add(CausalRun(id=run_id, dataset_id=dataset_id, anomaly_run_id=anomaly_run_id, status="completed",
                                  n_edges=len(graph.edges), n_incidents=len(roots.incidents),
                                  has_evaluation=evaluation is not None, config_json=cfg.model_dump_json(),
                                  created_at=created))
        logger.info("Causal run %s on %s: %d edges, %d incidents", run_id, dataset_id, len(graph.edges), len(roots.incidents))
        return self.get_run(run_id)

    def _anomaly_inputs(self, dataset_id: str, anomaly_run_id: str | None) -> tuple[str, AnomalyReport, AnomalyConfig]:
        if anomaly_run_id:
            record = self.anomalies._record(anomaly_run_id)  # 404 when unknown or malformed
            if record.dataset_id != dataset_id:
                raise BadRequestError(f"Anomaly run '{anomaly_run_id}' belongs to a different dataset.")
        else:
            anomaly_run_id = self.anomalies.detect(dataset_id, DetectRequest(evaluate=False)).run_id
        report, data = self.anomalies._report(anomaly_run_id)
        return anomaly_run_id, report, AnomalyConfig.model_validate(data["config"])

    def _evaluate(self, dataset_id: str, frame: pd.DataFrame, mask: np.ndarray, graph: CausalGraph,
                  roots: RootCauseReport, anomalies: list[Anomaly], cfg: CausalConfig) -> CausalEvaluation | None:
        try:
            truth = self.datasets.ground_truth(dataset_id).model_dump(mode="json")  # evaluation only, after inference
        except NotFoundError:
            return None
        return evaluate_all(frame, mask, graph, roots, anomalies, truth, cfg)

    @staticmethod
    def _overlay(anomalies: list[Anomaly], roots: RootCauseReport) -> dict[str, dict[str, Any]]:
        overlay: dict[str, dict[str, Any]] = {}
        for a in anomalies:
            if a.variable == "multivariate":
                continue
            o = overlay.setdefault(a.variable, {"status": "anomalous", "count": 0, "max_severity": None, "incident_ids": []})
            o["count"] += 1
            if o["max_severity"] is None or a.severity.rank > _SEV[o["max_severity"]]:
                o["max_severity"] = a.severity.value
        for inc in roots.incidents:
            for v in inc.anomalous_variables:
                overlay.setdefault(v, {"status": "anomalous", "count": 0, "max_severity": None, "incident_ids": []})["incident_ids"].append(inc.id)
        return overlay

    # --------------------------------------------------------------------------------- read
    def _record(self, run_id: str) -> CausalRun:
        self.storage.causal_path(run_id)  # validates the id format
        with self.session_factory() as session:
            record = session.get(CausalRun, run_id)
            if record is None:
                raise NotFoundError(f"Causal run '{run_id}' was not found.")
            session.expunge(record)
            return record

    def _data(self, run_id: str) -> dict[str, Any]:
        self._record(run_id)
        return self.storage.read_causal(run_id)

    def _graph(self, run_id: str) -> tuple[CausalGraph, dict[str, Any]]:
        data = self._data(run_id)
        return CausalGraph.model_validate(data["graph"]), data

    @staticmethod
    def _out(r: CausalRun) -> CausalRunOut:
        return CausalRunOut(run_id=r.id, dataset_id=r.dataset_id, anomaly_run_id=r.anomaly_run_id, status=r.status,
                            n_edges=r.n_edges, n_incidents=r.n_incidents, has_evaluation=r.has_evaluation,
                            created_at=r.created_at)

    def get_run(self, run_id: str) -> CausalRunDetail:
        record = self._record(run_id)
        graph, data = self._graph(run_id)
        return CausalRunDetail(**self._out(record).model_dump(), config=data["config"], n_baseline_rows=graph.n_baseline_rows,
                               parameters=graph.parameters, assumptions=graph.assumptions, warnings=graph.warnings)

    def list_runs(self, dataset_id: str) -> CausalRunList:
        self.datasets.get(dataset_id)
        with self.session_factory() as session:
            rows = session.scalars(select(CausalRun).where(CausalRun.dataset_id == dataset_id)
                                   .order_by(CausalRun.created_at.desc())).all()
            return CausalRunList(items=[self._out(r) for r in rows])

    def graph_view(self, run_id: str, *, min_confidence: float, status: str | None, variables: list[str] | None,
                   only_anomalous: bool, include_contemporaneous: bool, incident_id: str | None,
                   max_lag: int | None) -> GraphView:
        graph, data = self._graph(run_id)
        roots = RootCauseReport.model_validate(data["root_causes"])
        if status and status not in ("supported", "tentative"):
            raise BadRequestError("status must be 'supported' or 'tentative'.")
        if variables:
            bad = [v for v in variables if v not in {n.id for n in graph.nodes}]
            if bad:
                raise BadRequestError(f"Unknown variables {bad}.")
        if incident_id and incident_id not in {i.id for i in roots.incidents}:
            raise NotFoundError(f"Incident '{incident_id}' was not found in this run.")
        return build_view(run_id, graph.nodes, graph.edges, roots.incidents, data["overlay"], min_confidence=min_confidence,
                          status=status, variables=variables, only_anomalous=only_anomalous,
                          include_contemporaneous=include_contemporaneous, incident_id=incident_id, max_lag=max_lag)

    def edges(self, run_id: str, *, source: str | None, target: str | None, status: str | None, min_confidence: float,
              lag: int | None, contemporaneous: bool | None, sort: str, limit: int, offset: int) -> EdgePage:
        if sort not in EDGE_SORTS:
            raise BadRequestError(f"Unknown sort '{sort}'. Use one of {list(EDGE_SORTS)}.")
        graph, _ = self._graph(run_id)
        items = [e for e in graph.edges if e.confidence >= min_confidence
                 and (source is None or e.source == source) and (target is None or e.target == target)
                 and (status is None or e.status == status) and (lag is None or e.lag == lag)
                 and (contemporaneous is None or e.contemporaneous == contemporaneous)]
        key = {"confidence": lambda e: (-e.confidence, -e.strength), "strength": lambda e: (-e.strength, -e.confidence),
               "lag": lambda e: (e.lag, -e.confidence)}[sort]
        items.sort(key=key)
        return EdgePage(run_id=run_id, total=len(items), limit=limit, offset=offset, items=items[offset: offset + limit])

    def root_causes(self, run_id: str, *, incident_id: str | None, kind: str | None, min_confidence: float,
                    limit: int, offset: int) -> RootCausePage:
        data = self._data(run_id)
        report = RootCauseReport.model_validate(data["root_causes"])
        items: list[Incident] = []
        for inc in report.incidents:
            if incident_id and inc.id != incident_id:
                continue
            if kind and inc.kind != kind:
                continue
            hyps = [h for h in inc.hypotheses if h.confidence >= min_confidence]
            items.append(inc.model_copy(update={"hypotheses": hyps}))
        if incident_id and not items:
            raise NotFoundError(f"Incident '{incident_id}' was not found in this run.")
        return RootCausePage(run_id=run_id, total=len(items), limit=limit, offset=offset, weights=report.weights,
                             method_note=report.method_note, items=items[offset: offset + limit])

    def variable(self, run_id: str, variable: str) -> VariableRelations:
        graph, data = self._graph(run_id)
        node = next((n for n in graph.nodes if n.id == variable), None)
        if node is None:
            raise NotFoundError(f"Variable '{variable}' is not part of this causal graph.")
        directed = [e for e in graph.edges if e.direction == "directed"]
        report = RootCauseReport.model_validate(data["root_causes"])
        hyps = [{"incident_id": i.id, "rank": h.rank, "score": h.score, "confidence": h.confidence}
                for i in report.incidents for h in i.hypotheses if h.root_variable == variable]
        return VariableRelations(
            run_id=run_id, node=node,
            parents=[e for e in directed if e.target == variable], children=[e for e in directed if e.source == variable],
            undirected=[e for e in graph.edges if e.direction == "undirected" and variable in (e.source, e.target)],
            ancestors=_reach(directed, variable, reverse=True), descendants=_reach(directed, variable, reverse=False),
            anomaly=data["overlay"].get(variable, {"status": "normal", "count": 0, "max_severity": None, "incident_ids": []}),
            root_cause_hypotheses=hyps)

    def edge_evidence(self, run_id: str, source: str, target: str) -> EdgeEvidence:
        graph, data = self._graph(run_id)
        edge = next((e for e in graph.edges if (e.source == source and e.target == target)
                     or (e.contemporaneous and e.source == target and e.target == source)), None)
        if edge is None:
            raise NotFoundError(f"No edge between '{source}' and '{target}' in this run.")
        report = RootCauseReport.model_validate(data["root_causes"])
        used = [{"incident_id": i.id, "root_variable": h.root_variable, "rank": h.rank}
                for i in report.incidents for h in i.hypotheses
                for d in h.downstream if any(a == edge.source and b == edge.target for a, b in zip(d.path, d.path[1:]))]
        if edge.contemporaneous:
            text = "A same-time association that survived conditioning; time order cannot say which variable acts on which."
        else:
            text = (f"{edge.source} {edge.lag} step(s) earlier helps predict {edge.target} beyond what the other discovered "
                    f"parents explain ({edge.status}, confidence {edge.confidence:.2f}). A hypothesis under the stated assumptions.")
        return EdgeEvidence(run_id=run_id, edge=edge, interpretation=text, used_in_hypotheses=used)

    def evaluation(self, run_id: str) -> CausalEvaluation:
        data = self._data(run_id)
        if not data.get("evaluation"):
            raise NotFoundError("This run has no evaluation: the dataset has no ground truth, or evaluate=false was used.")
        return CausalEvaluation.model_validate(data["evaluation"])


_SEV = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}


def _reach(edges: list[CausalEdge], start: str, reverse: bool) -> list[PathInfo]:
    from collections import deque
    adj: dict[str, list[CausalEdge]] = {}
    for e in edges:
        adj.setdefault(e.target if reverse else e.source, []).append(e)
    out: list[PathInfo] = []
    seen = {start}
    q = deque([(start, [start], 0, 1.0)])
    while q:
        node, path, lag, conf = q.popleft()
        for e in adj.get(node, []):
            nxt = e.source if reverse else e.target
            if nxt in seen:
                continue
            seen.add(nxt)
            p = path + [nxt]
            out.append(PathInfo(variable=nxt, path=p if not reverse else p[::-1], total_lag_steps=lag + e.lag,
                                path_confidence=round(conf * e.confidence, 3)))
            q.append((nxt, p, lag + e.lag, conf * e.confidence))
    return out
