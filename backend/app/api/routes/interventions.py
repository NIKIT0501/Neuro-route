"""Intervention engine & what-if simulation endpoints (Phase 5). All simulated values are model estimates."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_intervention_service
from app.schemas.intervention import (
    CompareRequest, ComparisonResult, ExplanationOut, OptimizationOut, OptimizeRequest, ScenarioCreate, ScenarioDetail,
    ScenarioList, SimulationDetail, SimulationList, WhatIfRequest, WhatIfResult)
from app.services.intervention_service import InterventionService

router = APIRouter(tags=["interventions"])
Service = Annotated[InterventionService, Depends(get_intervention_service)]


@router.post("/causal-runs/{run_id}/scenarios", response_model=ScenarioDetail, status_code=201)
def create_scenario(run_id: str, request: ScenarioCreate, service: Service) -> ScenarioDetail:
    """Define and validate a scenario (do-interventions on actuators) for a causal run."""
    return service.create_scenario(run_id, request)


@router.get("/causal-runs/{run_id}/scenarios", response_model=ScenarioList)
def list_scenarios(run_id: str, service: Service) -> ScenarioList:
    return service.list_scenarios(run_id)


@router.get("/scenarios/{scenario_id}", response_model=ScenarioDetail)
def get_scenario(scenario_id: str, service: Service) -> ScenarioDetail:
    return service.get_scenario(scenario_id)


@router.post("/scenarios/{scenario_id}/simulations", response_model=WhatIfResult, status_code=201)
def run_what_if(scenario_id: str, service: Service, request: WhatIfRequest | None = None) -> WhatIfResult:
    """What-if: simulate the scenario with the do-operator and compare with the no-intervention forecast."""
    return service.what_if(scenario_id, request or WhatIfRequest())


@router.post("/causal-runs/{run_id}/comparisons", response_model=ComparisonResult, status_code=201)
def compare(run_id: str, request: CompareRequest, service: Service) -> ComparisonResult:
    """Compare no intervention, scenarios A/B, their combination and the optimized option."""
    return service.compare(run_id, request)


@router.post("/causal-runs/{run_id}/optimizations", response_model=OptimizationOut, status_code=201)
def run_optimization(run_id: str, service: Service, request: OptimizeRequest | None = None) -> OptimizationOut:
    """Find the smallest effective, safe, low-cost intervention (or explain why none exists)."""
    return service.optimize(run_id, request or OptimizeRequest())


@router.get("/causal-runs/{run_id}/simulations", response_model=SimulationList)
def simulation_history(run_id: str, service: Service, kind: str | None = Query(None, description="whatif | comparison | optimization"),
                       limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)) -> SimulationList:
    return service.history(run_id, kind=kind, limit=limit, offset=offset)


@router.get("/simulations/{simulation_id}", response_model=SimulationDetail)
def get_simulation(simulation_id: str, service: Service) -> SimulationDetail:
    return service.get_simulation(simulation_id)


@router.get("/simulations/{simulation_id}/explanation", response_model=ExplanationOut)
def get_explanation(simulation_id: str, service: Service) -> ExplanationOut:
    return service.explanation(simulation_id)
