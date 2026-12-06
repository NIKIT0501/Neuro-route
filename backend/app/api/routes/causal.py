from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_causal_service
from app.causal.evaluation import CausalEvaluation
from app.causal.viz import GraphView
from app.schemas.causal import (
    CausalRunDetail,
    CausalRunList,
    CausalRunRequest,
    EdgeEvidence,
    EdgePage,
    RootCausePage,
    VariableRelations,
)
from app.services.causal_service import CausalService

router = APIRouter(tags=["causal"])
Service = Annotated[CausalService, Depends(get_causal_service)]


@router.post("/datasets/{dataset_id}/causal-runs", response_model=CausalRunDetail, status_code=201)
def run_causal(dataset_id: str, service: Service, request: CausalRunRequest | None = None) -> CausalRunDetail:
    """Discover the lagged causal graph on the clean baseline, rank root causes, optionally evaluate."""
    return service.run(dataset_id, request or CausalRunRequest())


@router.get("/datasets/{dataset_id}/causal-runs", response_model=CausalRunList)
def list_causal_runs(dataset_id: str, service: Service) -> CausalRunList:
    return service.list_runs(dataset_id)


@router.get("/causal-runs/{run_id}", response_model=CausalRunDetail)
def get_causal_run(run_id: str, service: Service) -> CausalRunDetail:
    return service.get_run(run_id)


@router.get("/causal-runs/{run_id}/graph", response_model=GraphView)
def causal_graph(
    run_id: str, service: Service,
    min_confidence: Annotated[float, Query(ge=0, le=1)] = 0.0,
    status: Annotated[str | None, Query(description="supported | tentative")] = None,
    variable: Annotated[list[str] | None, Query(description="Repeat to keep only these variables.")] = None,
    only_anomalous: Annotated[bool, Query()] = False,
    include_contemporaneous: Annotated[bool, Query()] = True,
    incident_id: Annotated[str | None, Query(max_length=40, description="Highlight this incident's root cause.")] = None,
    max_lag: Annotated[int | None, Query(ge=0, le=50)] = None,
) -> GraphView:
    """Frontend-ready graph JSON with root-cause / downstream highlighting and anomaly overlays."""
    return service.graph_view(run_id, min_confidence=min_confidence, status=status, variables=variable,
                              only_anomalous=only_anomalous, include_contemporaneous=include_contemporaneous,
                              incident_id=incident_id, max_lag=max_lag)


@router.get("/causal-runs/{run_id}/edges", response_model=EdgePage)
def causal_edges(
    run_id: str, service: Service,
    source: Annotated[str | None, Query(max_length=100)] = None,
    target: Annotated[str | None, Query(max_length=100)] = None,
    status: Annotated[str | None, Query(description="supported | tentative")] = None,
    min_confidence: Annotated[float, Query(ge=0, le=1)] = 0.0,
    lag: Annotated[int | None, Query(ge=0, le=50)] = None,
    contemporaneous: Annotated[bool | None, Query()] = None,
    sort: Annotated[str, Query(description="confidence | strength | lag")] = "confidence",
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> EdgePage:
    return service.edges(run_id, source=source, target=target, status=status, min_confidence=min_confidence, lag=lag,
                         contemporaneous=contemporaneous, sort=sort, limit=limit, offset=offset)


@router.get("/causal-runs/{run_id}/edges/{source}/{target}", response_model=EdgeEvidence)
def causal_edge_evidence(run_id: str, source: str, target: str, service: Service) -> EdgeEvidence:
    """Evidence and confidence behind one edge, and the root-cause hypotheses that rely on it."""
    return service.edge_evidence(run_id, source, target)


@router.get("/causal-runs/{run_id}/root-causes", response_model=RootCausePage)
def root_causes(
    run_id: str, service: Service,
    incident_id: Annotated[str | None, Query(max_length=40)] = None,
    kind: Annotated[str | None, Query(description="failure | operating_condition_change | unexplained")] = None,
    min_confidence: Annotated[float, Query(ge=0, le=1)] = 0.0,
    limit: Annotated[int, Query(ge=1, le=200)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> RootCausePage:
    return service.root_causes(run_id, incident_id=incident_id, kind=kind, min_confidence=min_confidence,
                               limit=limit, offset=offset)


@router.get("/causal-runs/{run_id}/variables/{variable}", response_model=VariableRelations)
def variable_relations(run_id: str, variable: str, service: Service) -> VariableRelations:
    """Parents, children, ancestors, descendants and root-cause involvement of one variable."""
    return service.variable(run_id, variable)


@router.get("/causal-runs/{run_id}/evaluation", response_model=CausalEvaluation)
def causal_evaluation(run_id: str, service: Service) -> CausalEvaluation:
    """Discovered graph and root-cause ranking vs the Phase 2 ground truth (scoring only)."""
    return service.evaluation(run_id)
