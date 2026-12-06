"""Request/response schemas for the causal endpoints."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.causal.config import CausalConfig
from app.causal.graph import CausalEdge, CausalNode
from app.causal.rootcause import Incident


class CausalRunRequest(BaseModel):
    config: CausalConfig = Field(default_factory=CausalConfig, description="All discovery / ranking parameters.")
    anomaly_run_id: str | None = Field(None, description="Existing Phase 3 run to use; default: run Phase 3 with defaults.")
    evaluate: bool = Field(True, description="Compare with the Phase 2 ground truth when the dataset has it.")


class CausalRunOut(BaseModel):
    run_id: str
    dataset_id: str
    anomaly_run_id: str
    status: str
    n_edges: int
    n_incidents: int
    has_evaluation: bool
    created_at: datetime


class CausalRunDetail(CausalRunOut):
    config: dict[str, Any]
    n_baseline_rows: int
    parameters: dict[str, Any]
    assumptions: list[str]
    warnings: list[str]


class CausalRunList(BaseModel):
    items: list[CausalRunOut]


class EdgePage(BaseModel):
    run_id: str
    total: int
    limit: int
    offset: int
    items: list[CausalEdge]


class RootCausePage(BaseModel):
    run_id: str
    total: int
    limit: int
    offset: int
    weights: dict[str, float]
    method_note: str
    items: list[Incident]


class PathInfo(BaseModel):
    variable: str
    path: list[str]
    total_lag_steps: int
    path_confidence: float


class VariableRelations(BaseModel):
    run_id: str
    node: CausalNode
    parents: list[CausalEdge]
    children: list[CausalEdge]
    undirected: list[CausalEdge]
    ancestors: list[PathInfo]
    descendants: list[PathInfo]
    anomaly: dict[str, Any]
    root_cause_hypotheses: list[dict[str, Any]]


class EdgeEvidence(BaseModel):
    run_id: str
    edge: CausalEdge
    interpretation: str
    used_in_hypotheses: list[dict[str, Any]]
