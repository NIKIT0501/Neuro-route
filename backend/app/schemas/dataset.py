"""Request/response schemas for the dataset endpoints."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.data.generators.faults import SCENARIO_NAMES
from app.data.ingestion.quality import DataQualityReport


class GenerateRequest(BaseModel):
    name: str | None = Field(None, max_length=200)
    seed: int = Field(42, ge=0, le=2**32 - 1)
    n_steps: int = Field(10_000, ge=2_000, le=200_000)
    step_seconds: int = Field(60, ge=1, le=3_600)
    scenarios: list[str] | None = Field(
        None, description=f"Subset of {list(SCENARIO_NAMES)}; omit for all.")
    inject_quality_issues: bool = True

    @field_validator("scenarios")
    @classmethod
    def _known(cls, value: list[str] | None) -> list[str] | None:
        unknown = sorted(set(value or []) - set(SCENARIO_NAMES))
        if unknown:
            raise ValueError(f"Unknown scenarios {unknown}. Valid: {list(SCENARIO_NAMES)}")
        return value


class VariableOut(BaseModel):
    name: str
    role: str
    unit: str
    component: str
    min_value: float | None
    max_value: float | None
    nominal: float | None
    action_cost: float | None


class DatasetOut(BaseModel):
    id: str
    name: str
    source: str
    status: str
    seed: int | None
    n_rows: int
    n_variables: int
    n_events: int
    start: datetime | None
    end: datetime | None
    step_seconds: float | None
    has_ground_truth: bool
    created_at: datetime


class DatasetDetail(DatasetOut):
    variables: list[VariableOut]
    scenarios: list[dict[str, Any]] = []


class DatasetList(BaseModel):
    items: list[DatasetOut]


class PreviewOut(BaseModel):
    dataset_id: str
    source: str
    columns: list[str]
    rows: list[list[Any]]
    offset: int
    total_rows: int


class VariableStats(BaseModel):
    unit: str
    count: int
    missing: int
    mean: float | None
    std: float | None
    min: float | None
    p25: float | None
    median: float | None
    p75: float | None
    max: float | None


class StatisticsOut(BaseModel):
    dataset_id: str
    variables: dict[str, VariableStats]
    quality: DataQualityReport


class GroundTruthOut(BaseModel):
    dataset_id: str
    nodes: list[dict[str, Any]]
    edges: list[dict[str, Any]]
    episodes: list[dict[str, Any]]
    simplifications: list[str]
