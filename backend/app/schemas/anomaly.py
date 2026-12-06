"""Request/response schemas for the anomaly endpoints."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.anomaly.config import AnomalyConfig
from app.anomaly.evaluation import EvaluationReport
from app.anomaly.results import Anomaly


class DetectRequest(BaseModel):
    config: AnomalyConfig = Field(default_factory=AnomalyConfig, description="All detection parameters (see docs/anomaly_detection.md).")
    evaluate: bool = Field(True, description="Evaluate against ground-truth labels when the dataset has them.")


class AnomalyRunOut(BaseModel):
    run_id: str
    dataset_id: str
    status: str
    methods: list[str]
    train_steps: int
    n_anomalies: int
    has_evaluation: bool
    created_at: datetime


class AnomalyRunDetail(AnomalyRunOut):
    config: dict[str, Any]
    thresholds: dict[str, float]
    train_start: datetime
    train_end: datetime
    monitored_rows: int
    skipped_missing_rows: int
    out_of_context_rows: int
    notes: list[str]


class AnomalyRunList(BaseModel):
    items: list[AnomalyRunOut]


class AnomalyPage(BaseModel):
    run_id: str
    total: int
    limit: int
    offset: int
    items: list[Anomaly]


class MethodCount(BaseModel):
    method: str
    n_anomalies: int
    by_severity: dict[str, int]
    total_anomalous_steps: int


class AnomalyStatistics(BaseModel):
    run_id: str
    total: int
    by_severity: dict[str, int]
    by_method: list[MethodCount]
    by_variable: dict[str, int]
    by_type: dict[str, int]
    first_detected_at: datetime | None
    last_detected_at: datetime | None
    mean_duration_steps: float | None


EvaluationOut = EvaluationReport
