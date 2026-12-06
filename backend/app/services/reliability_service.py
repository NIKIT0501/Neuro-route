"""Reliability service: sensor diagnostics and confidence assessments for a causal run (Phase 6)."""

import logging

from app.core.errors import BadRequestError
from app.intervention.config import FullConfig
from app.intervention.interventions import InterventionError
from app.intervention.model import ModelError
from app.intervention.optimizer import optimize
from app.reliability.confidence import ReliabilityConfig, RunReliability, assess_run
from app.reliability.recommendation import (RecommendationReliability, assess_intervention, assess_optimization, backtest, combine)
from app.reliability.sensors import SensorConfig, SensorDiagnostics, diagnose
from app.schemas.reliability import RecommendationAssessRequest
from app.services.intervention_service import InterventionService

logger = logging.getLogger(__name__)


class ReliabilityService:
    def __init__(self, interventions: InterventionService) -> None:
        self.iv = interventions
        self.causal = interventions.causal
        self.anomalies = interventions.anomalies
        self._diag: dict[tuple, SensorDiagnostics] = {}

    # ----------------------------------------------------------------------------------- inputs
    def _raw_missing(self, dataset_id: str) -> dict[str, int]:
        try:  # metadata JSON only: no need to load and summarise the whole dataset on every request
            return dict(self.anomalies.datasets.storage.read_json(dataset_id)["quality"]["missing_values_raw"])
        except Exception:  # quality info is optional context
            return {}

    def _spikes_corrected(self, dataset_id: str) -> dict[str, int]:
        try:
            return dict(self.anomalies.datasets.storage.read_json(dataset_id)["quality"]["spikes_corrected"])
        except Exception:
            return {}

    def _diagnostics(self, run_id: str, dataset_id: str, cfg: SensorConfig | None) -> SensorDiagnostics:
        key = (run_id, cfg.model_dump_json() if cfg else "")
        if key not in self._diag:  # deterministic function of the (immutable) run: safe to reuse
            frame, context, guard, graph, _ = self.iv._inputs(run_id)
            self._diag[key] = diagnose(frame, context, graph, cfg, self._raw_missing(dataset_id), guard,
                                         self._spikes_corrected(dataset_id))
            while len(self._diag) > 16:
                self._diag.pop(next(iter(self._diag)))
        return self._diag[key]

    def sensor_diagnostics(self, run_id: str, cfg: SensorConfig | None = None) -> SensorDiagnostics:
        record = self.causal._record(run_id)  # 404 on unknown run (also after the dataset was deleted)
        return self._diagnostics(run_id, record.dataset_id, cfg)

    def _incident(self, roots, incident_id: str | None):
        cands = [i for i in roots.incidents if i.kind in ("failure", "unexplained")]
        if incident_id:
            inc = next((i for i in roots.incidents if i.id == incident_id), None)
            if inc is None:
                raise BadRequestError(f"Incident '{incident_id}' was not found in this causal run.")
            return inc
        if not cands:
            return None
        rank = {"CRITICAL": 3, "HIGH": 2, "MEDIUM": 1, "LOW": 0}
        return max(cands, key=lambda i: (rank.get(str(i.max_severity).upper(), 0), i.end))

    def run_reliability(self, run_id: str, incident_id: str | None = None, cfg: ReliabilityConfig | None = None) -> RunReliability:
        record = self.causal._record(run_id)
        frame, context, guard, graph, roots = self.iv._inputs(run_id)
        report, _ = self.anomalies._report(record.anomaly_run_id)
        diag = self._diagnostics(run_id, record.dataset_id, None)
        return assess_run(incident=self._incident(roots, incident_id), graph=graph, anomalies=report, sensors=diag, frame=frame,
                          context=context, guard=guard, cfg=cfg)

    def recommendation(self, run_id: str, req: RecommendationAssessRequest) -> RecommendationReliability:
        run = self.run_reliability(run_id, req.incident_id, req.reliability)
        eng = self.iv.engine(run_id, req.config, req.incident_id)
        _, _, _, _, roots = self.iv._inputs(run_id)
        base = eng.outcome("no_intervention", "baseline", eng.baseline())
        bt = backtest(eng, roots.incidents, req.reliability)
        opt_comp = None
        try:
            if req.scenario is not None:
                outcome = eng.outcome("scenario", "scenario", eng.evaluate(eng.resolve(req.scenario, False), ensemble=True))
            else:
                result = optimize(eng)
                outcome = result.selected or base
                stability = self._stability(run_id, req, result) if req.stability_seeds else None
                opt_comp = assess_optimization(result, eng, req.reliability, stability)
        except (InterventionError, ModelError) as exc:
            raise BadRequestError(str(exc)) from exc
        interv = assess_intervention(eng, outcome, base, bt, req.reliability)
        return combine(run, interv, opt_comp, bt)

    def _stability(self, run_id: str, req: RecommendationAssessRequest, ref) -> float:
        def key(res) -> tuple[frozenset, float]:
            s = res.selected
            return (frozenset(i.variable for i in s.interventions), s.cost.total) if s else (frozenset(), 0.0)
        ref_vars, ref_cost = key(ref)
        same = 0
        for k in range(req.stability_seeds):
            cfg = FullConfig.model_validate(req.config.model_dump())
            cfg.simulation.seed = cfg.simulation.seed + 1000 * (k + 1)
            res = optimize(self.iv.engine(run_id, cfg, req.incident_id))
            v, c = key(res)
            same += int(v == ref_vars and abs(c - ref_cost) <= 0.1 * max(ref_cost, 1e-9))
        return same / req.stability_seeds
