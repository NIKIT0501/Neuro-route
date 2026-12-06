from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.anomaly.evaluation import EvaluationReport
from app.anomaly.results import Severity
from app.api.deps import get_anomaly_service
from app.schemas.anomaly import (
    AnomalyPage,
    AnomalyRunDetail,
    AnomalyRunList,
    AnomalyStatistics,
    DetectRequest,
)
from app.services.anomaly_service import AnomalyService

router = APIRouter(tags=["anomalies"])
Service = Annotated[AnomalyService, Depends(get_anomaly_service)]


@router.post("/datasets/{dataset_id}/anomaly-runs", response_model=AnomalyRunDetail, status_code=201)
def run_detection(dataset_id: str, service: Service, request: DetectRequest | None = None) -> AnomalyRunDetail:
    """Fit baselines on the training window, detect anomalies, (optionally) evaluate against labels."""
    return service.detect(dataset_id, request or DetectRequest())


@router.get("/datasets/{dataset_id}/anomaly-runs", response_model=AnomalyRunList)
def list_runs(dataset_id: str, service: Service) -> AnomalyRunList:
    return service.list_runs(dataset_id)


@router.get("/anomaly-runs/{run_id}", response_model=AnomalyRunDetail)
def get_run(run_id: str, service: Service) -> AnomalyRunDetail:
    return service.get_run(run_id)


@router.get("/anomaly-runs/{run_id}/anomalies", response_model=AnomalyPage)
def list_anomalies(
    run_id: str, service: Service,
    severity: Annotated[list[Severity] | None, Query(description="Repeat to allow several levels.")] = None,
    min_severity: Annotated[Severity | None, Query()] = None,
    variable: Annotated[str | None, Query(max_length=100)] = None,
    method: Annotated[str | None, Query(max_length=30)] = None,
    anomaly_type: Annotated[str | None, Query(max_length=30)] = None,
    start: Annotated[datetime | None, Query(description="Anomaly must end at or after this time.")] = None,
    end: Annotated[datetime | None, Query(description="Anomaly must start at or before this time.")] = None,
    sort: Annotated[str, Query(description="time | severity | score")] = "time",
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AnomalyPage:
    return service.anomalies(run_id, severity=severity, min_severity=min_severity, variable=variable,
                             method=method, anomaly_type=anomaly_type, start=start, end=end, sort=sort,
                             limit=limit, offset=offset)


@router.get("/anomaly-runs/{run_id}/statistics", response_model=AnomalyStatistics)
def anomaly_statistics(run_id: str, service: Service) -> AnomalyStatistics:
    return service.statistics(run_id)


@router.get("/anomaly-runs/{run_id}/evaluation", response_model=EvaluationReport)
def anomaly_evaluation(run_id: str, service: Service) -> EvaluationReport:
    """Per-method precision/recall/F1/FPR/latency and per-scenario recall (labels used for scoring only)."""
    return service.evaluation(run_id)
