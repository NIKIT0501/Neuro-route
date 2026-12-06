"""Reliability endpoints (Phase 6): sensor diagnostics and confidence assessments. Scores are evidence indices, not probabilities."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_reliability_service
from app.reliability.confidence import RunReliability
from app.reliability.recommendation import RecommendationReliability
from app.reliability.sensors import SensorDiagnostics
from app.schemas.reliability import RecommendationAssessRequest
from app.services.reliability_service import ReliabilityService

router = APIRouter(tags=["reliability"])
Service = Annotated[ReliabilityService, Depends(get_reliability_service)]


@router.get("/causal-runs/{run_id}/sensor-diagnostics", response_model=SensorDiagnostics)
def sensor_diagnostics(run_id: str, service: Service) -> SensorDiagnostics:
    """Frozen/missing/spike/drift/shift findings and the propagation check (physical change vs sensor fault)."""
    return service.sensor_diagnostics(run_id)


@router.get("/causal-runs/{run_id}/reliability", response_model=RunReliability)
def run_reliability(run_id: str, service: Service, incident_id: Annotated[str | None, Query()] = None) -> RunReliability:
    """Separate confidence for data quality, anomaly detection, causal structure and the root-cause hypothesis."""
    return service.run_reliability(run_id, incident_id)


@router.post("/causal-runs/{run_id}/reliability/recommendation", response_model=RecommendationReliability)
def recommendation_reliability(run_id: str, request: RecommendationAssessRequest, service: Service) -> RecommendationReliability:
    """Confidence in intervention predictions and in the optimizer's recommendation (or a given scenario)."""
    return service.recommendation(run_id, request)
