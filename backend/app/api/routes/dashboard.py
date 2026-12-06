"""Dashboard summary endpoint: everything a dashboard needs for one run in one response."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_dashboard_service
from app.schemas.dashboard import Dashboard
from app.services.dashboard_service import DashboardService

router = APIRouter(tags=["dashboard"])
Service = Annotated[DashboardService, Depends(get_dashboard_service)]


@router.get("/causal-runs/{run_id}/dashboard", response_model=Dashboard)
def dashboard(run_id: str, service: Service, incident_id: Annotated[str | None, Query()] = None,
              include_optimization: Annotated[bool, Query()] = False,
              top_anomalies: Annotated[int, Query(ge=1, le=100)] = 10) -> Dashboard:
    """Overview, causal graph, anomaly monitoring, what-if inputs, optimization, explanation, and the pipeline status."""
    return service.build(run_id, incident_id, include_optimization, top_anomalies)
