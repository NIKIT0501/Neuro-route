"""Dashboard summary: composes existing services into one response. No new computation beyond what they provide."""

import logging

from app.core.errors import BadRequestError
from app.data.variables import VARIABLE_BY_NAME
from app.intervention.config import FullConfig
from app.intervention.explain import explain_optimization
from app.intervention.interventions import InterventionError
from app.intervention.model import ModelError
from app.intervention.optimizer import optimize
from app.schemas.dashboard import (AnomalyMonitoring, ControlVariable, Dashboard, ExplanationPanel, IncidentCard, OptimizationPanel,
                                   Overview, PipelineStage, WhatIfPanel)
from app.schemas.reliability import RecommendationAssessRequest
from app.services.reliability_service import ReliabilityService

logger = logging.getLogger(__name__)
API = "/api/v1"


class DashboardService:
    def __init__(self, reliability: ReliabilityService) -> None:
        self.rel = reliability
        self.iv = reliability.iv
        self.causal = reliability.causal
        self.anomalies = reliability.anomalies

    def build(self, run_id: str, incident_id: str | None, include_optimization: bool, top_anomalies: int) -> Dashboard:
        record = self.causal._record(run_id)  # 404 on unknown run
        _, _, _, graph, roots = self.iv._inputs(run_id)
        incident = self.rel._incident(roots, incident_id)  # 400 on unknown incident id
        inc_id = incident.id if incident else None
        reliability = self.rel.run_reliability(run_id, inc_id)
        diag = self.rel.sensor_diagnostics(run_id)
        view = self.causal.graph_view(run_id, min_confidence=0.0, status=None, variables=None, only_anomalous=False,
                                      include_contemporaneous=True, incident_id=inc_id, max_lag=None)
        stats = self.anomalies.statistics(record.anomaly_run_id)
        page = self.anomalies.anomalies(record.anomaly_run_id, severity=None, min_severity=None, variable=None, method=None,
                                        anomaly_type=None, start=None, end=None, sort="severity", limit=top_anomalies, offset=0)
        cards = [IncidentCard(id=i.id, kind=i.kind, start=i.start.isoformat(), end=i.end.isoformat(), max_severity=str(i.max_severity),
                              anomalous_variables=i.anomalous_variables,
                              top_root_candidate=i.hypotheses[0].root_variable if i.hypotheses else None,
                              top_root_confidence=i.hypotheses[0].confidence if i.hypotheses else None) for i in roots.incidents]
        what_if, optimization, expl_opt = self._intervention_panels(run_id, inc_id, incident is not None, include_optimization)
        hyps = [h.model_dump(mode="json") for h in (incident.hypotheses if incident else [])]
        stages = self._pipeline(run_id, record.dataset_id, record.anomaly_run_id, incident is not None, optimization.computed)
        return Dashboard(
            pipeline=stages,
            overview=Overview(run_id=run_id, dataset_id=record.dataset_id, anomaly_run_id=record.anomaly_run_id, selected_incident_id=inc_id,
                              n_edges=len(graph.edges), n_incidents=len(roots.incidents), incidents=cards,
                              reliability_overall=reliability.overall, reliability_limiting_component=reliability.limiting_component),
            causal_graph=view,
            anomaly_monitoring=AnomalyMonitoring(statistics=stats, top_anomalies=page.items),
            what_if=what_if, optimization=optimization,
            explanation=ExplanationPanel(root_cause_hypotheses=hyps, reliability=reliability, sensor_warnings=diag.warnings,
                                         optimization_explanation=expl_opt, causal_statement=reliability.causal_statement,
                                         limitations=list(dict.fromkeys(diag.limitations + (expl_opt.limitations if expl_opt else [])))),
            notes=["Confidence levels are evidence indices, not probabilities; see evaluation/comparison_report.md for how they related to outcomes.",
                   "Optimization is computed only when include_optimization=true (first call about 2-3 s on 10,000 rows, then cached).",
                   "All data here is synthetic unless you supplied your own dataset."])

    def _pipeline(self, run_id: str, dataset_id: str, anomaly_run_id: str, has_incident: bool, opt_done: bool) -> list[PipelineStage]:
        R = f"{API}/causal-runs/{run_id}"
        return [
            PipelineStage(stage="data_input", status="done", detail="Dataset ingested, validated, cleaned.", endpoint=f"{API}/datasets/{dataset_id}"),
            PipelineStage(stage="data_quality", status="done", detail="Sensor diagnostics: frozen, gap, spike, shift/drift, propagation check.",
                          endpoint=f"{R}/sensor-diagnostics"),
            PipelineStage(stage="anomaly_detection", status="done", detail="Context-aware detectors and severity.",
                          endpoint=f"{API}/anomaly-runs/{anomaly_run_id}/anomalies"),
            PipelineStage(stage="causal_discovery", status="done", detail="Lagged causal graph (hypotheses, not proven).", endpoint=f"{R}/graph"),
            PipelineStage(stage="root_cause", status="done" if has_incident else "unavailable",
                          detail="Ranked root-cause hypotheses per incident." if has_incident else "No failure incident in this run.",
                          endpoint=f"{R}/root-causes"),
            PipelineStage(stage="confidence", status="done", detail="Separate evidence indices per component.", endpoint=f"{R}/reliability"),
            PipelineStage(stage="what_if", status="available" if has_incident else "unavailable",
                          detail="Run do()-style scenarios on the structural model.", endpoint=f"{R}/scenarios"),
            PipelineStage(stage="optimization", status="done" if opt_done else ("not_computed" if has_incident else "unavailable"),
                          detail="Smallest effective, safe intervention set.", endpoint=f"{R}/optimizations"),
            PipelineStage(stage="recommendation", status="done" if opt_done else ("not_computed" if has_incident else "unavailable"),
                          detail="Recommendation with its own confidence.", endpoint=f"{R}/reliability/recommendation"),
        ]

    def _intervention_panels(self, run_id: str, inc_id: str | None, has_incident: bool, include_opt: bool):
        if not has_incident:
            reason = "No failure incident in this run."
            return WhatIfPanel(available=False, reason=reason), OptimizationPanel(computed=False, reason=reason), None
        try:
            eng = self.iv.engine(run_id, FullConfig(), inc_id)
        except (BadRequestError, InterventionError, ModelError) as exc:
            reason = str(getattr(exc, "detail", exc))
            return WhatIfPanel(available=False, reason=reason), OptimizationPanel(computed=False, reason=reason), None
        ctrl = []
        for v, (lo, hi) in eng.cfg.safety.operating_ranges.items():
            spec = VARIABLE_BY_NAME.get(v)
            if spec is not None and spec.role == "controllable" and v in eng.current:
                ctrl.append(ControlVariable(variable=v, current_value=round(eng.current[v], 4), min=lo, max=hi))
        what_if = WhatIfPanel(available=True, controllable=ctrl, targets=list(eng.targets))
        if not include_opt:
            return what_if, OptimizationPanel(computed=False, reason="Pass include_optimization=true to compute it."), None
        try:
            result = optimize(eng)
            rec = self.rel.recommendation(run_id, RecommendationAssessRequest(incident_id=inc_id))
        except (InterventionError, ModelError, BadRequestError) as exc:
            return what_if, OptimizationPanel(computed=False, reason=str(getattr(exc, "detail", exc))), None
        sel = result.selected
        panel = OptimizationPanel(
            computed=True, status=result.status,
            selected_interventions=[i.model_dump(mode="json") for i in sel.interventions] if sel else [],
            cost=sel.cost.total if sel else None, target_probability=sel.target_probability if sel else None,
            infeasibility=result.infeasibility, n_evaluated=result.n_evaluated, recommendation_reliability=rec)
        return what_if, panel, explain_optimization(eng, result)
