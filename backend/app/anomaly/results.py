"""Standardised anomaly result format (consumed by the API and, later, Phase 4)."""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

    @property
    def rank(self) -> int:
        return list(Severity).index(self)


class AnomalyType(str, Enum):
    SPIKE = "spike"
    DROP = "drop"
    LEVEL_SHIFT = "level_shift"
    DRIFT = "drift"
    PERSISTENT = "persistent_deviation"
    COLLECTIVE = "collective"


class Anomaly(BaseModel):
    id: int
    method: str
    variable: str = Field(description="Sensor name, or 'multivariate' for joint detectors.")
    anomaly_type: AnomalyType
    direction: str = Field(description="'above' | 'below' | 'mixed' relative to the expected value.")
    contextual: bool = Field(False, description="Deviation is relative to the operating context, "
                                                "while the raw value is still inside its normal range.")
    detected_at: datetime = Field(description="Timestamp of the first alarm (when the system could know).")
    onset_at: datetime = Field(description="Estimated start of the deviation (traced back from detection).")
    end_at: datetime
    peak_at: datetime
    duration_steps: int
    observed_value: float | None = None
    expected_value: float | None = None
    unit: str = ""
    score: float = Field(description="Peak method score (robust |z|, CUSUM statistic, or Mahalanobis distance).")
    threshold: float
    severity: Severity
    severity_basis: str
    explanation: str
    related_variables: list[str] = []
    related_features: dict[str, float | None] = {}


class AnomalyReport(BaseModel):
    methods: list[str]
    n_rows: int
    n_variables: int
    train_steps: int
    train_start: datetime
    train_end: datetime
    monitored_rows: int
    skipped_missing_rows: int
    out_of_context_rows: int
    thresholds: dict[str, float]
    anomalies: list[Anomaly]
    notes: list[str] = []

    def by_method(self) -> dict[str, list[Anomaly]]:
        out: dict[str, list[Anomaly]] = {m: [] for m in self.methods}
        for a in self.anomalies:
            out.setdefault(a.method, []).append(a)
        return out


def as_dict(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(mode="json")
