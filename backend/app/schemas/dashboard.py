"""Dashboard summary contract. One response, built only from the engines' real outputs; the browser draws, it does not compute."""

from typing import Any

from pydantic import BaseModel, Field

from app.anomaly.results import Anomaly
from app.causal.viz import GraphView
from app.causal.rootcause import Incident
from app.intervention.explain import Explanation
from app.reliability.confidence import RunReliability
from app.reliability.recommendation import RecommendationReliability
from app.schemas.anomaly import AnomalyStatistics


class PipelineStage(BaseModel):
    stage: str = Field(description="data_input | data_quality | anomaly_detection | causal_discovery | root_cause | confidence | what_if | optimization | recommendation")
    status: str = Field(description="done | available | not_computed | unavailable")
    detail: str
    endpoint: str | None = None


class IncidentCard(BaseModel):
    id: str
    kind: str
    start: str
    end: str
    max_severity: str
    anomalous_variables: list[str]
    top_root_candidate: str | None
    top_root_confidence: float | None


class Overview(BaseModel):  # section A
    run_id: str
    dataset_id: str
    anomaly_run_id: str
    selected_incident_id: str | None
    n_edges: int
    n_incidents: int
    incidents: list[IncidentCard]
    reliability_overall: str
    reliability_limiting_component: str


class AnomalyMonitoring(BaseModel):  # section C
    statistics: AnomalyStatistics
    top_anomalies: list[Anomaly]


class ControlVariable(BaseModel):
    variable: str
    current_value: float
    min: float
    max: float


class WhatIfPanel(BaseModel):  # section D (the computation itself is POST /scenarios + /what-if)
    available: bool
    reason: str | None = None
    controllable: list[ControlVariable] = []
    targets: list[str] = []
    how_to_run: str = ("POST /api/v1/causal-runs/{run_id}/scenarios with interventions, then POST /api/v1/scenarios/{scenario_id}/what-if; "
                       "POST /api/v1/causal-runs/{run_id}/comparisons compares several scenarios.")


class OptimizationPanel(BaseModel):  # section E
    computed: bool
    reason: str | None = None
    status: str | None = None
    selected_interventions: list[dict[str, Any]] = []
    cost: float | None = None
    target_probability: float | None = None
    infeasibility: list[dict] = []
    n_evaluated: int | None = None
    recommendation_reliability: RecommendationReliability | None = None


class ExplanationPanel(BaseModel):  # section F
    root_cause_hypotheses: list[dict[str, Any]]
    reliability: RunReliability
    sensor_warnings: list[str]
    optimization_explanation: Explanation | None = None
    causal_statement: str
    limitations: list[str]


class Dashboard(BaseModel):
    pipeline: list[PipelineStage]
    overview: Overview
    causal_graph: GraphView  # section B
    anomaly_monitoring: AnomalyMonitoring
    what_if: WhatIfPanel
    optimization: OptimizationPanel
    explanation: ExplanationPanel
    notes: list[str]
