from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile

from app.api.deps import get_dataset_service
from app.core.config import get_settings
from app.core.errors import BadRequestError, PayloadTooLargeError
from app.schemas.dataset import (
    DatasetDetail,
    DatasetList,
    GenerateRequest,
    GroundTruthOut,
    PreviewOut,
    StatisticsOut,
)
from app.services.dataset_service import DatasetService

router = APIRouter(prefix="/datasets", tags=["datasets"])
Service = Annotated[DatasetService, Depends(get_dataset_service)]


async def _read_limited(file: UploadFile, what: str) -> bytes:
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise PayloadTooLargeError(f"The {what} file exceeds {get_settings().max_upload_mb} MB.")
    return data


@router.post("/generate", response_model=DatasetDetail, status_code=201)
def generate_dataset(request: GenerateRequest, service: Service) -> DatasetDetail:
    """Generate the synthetic industrial dataset (with ground truth) and process it."""
    return service.generate(request)


@router.post("/upload", response_model=DatasetDetail, status_code=201)
async def upload_dataset(
    service: Service,
    metrics_file: Annotated[UploadFile, File(description="CSV with a 'timestamp' column")],
    events_file: Annotated[UploadFile | None, File(description="Optional events CSV")] = None,
    name: Annotated[str, Form(max_length=200)] = "",
) -> DatasetDetail:
    metrics = await _read_limited(metrics_file, "metrics")
    events = await _read_limited(events_file, "events") if events_file is not None else None
    dataset_name = name.strip() or (metrics_file.filename or "").strip() or "Uploaded dataset"
    if not metrics:
        raise BadRequestError("The metrics file is empty.")
    return service.ingest_upload(dataset_name, metrics, events or None)


@router.get("", response_model=DatasetList)
def list_datasets(service: Service) -> DatasetList:
    return service.list_datasets()


@router.get("/{dataset_id}", response_model=DatasetDetail)
def get_dataset(dataset_id: str, service: Service) -> DatasetDetail:
    return service.get(dataset_id)


@router.get("/{dataset_id}/preview", response_model=PreviewOut)
def preview_dataset(
    dataset_id: str, service: Service,
    source: Annotated[str, Query(description="raw | processed | events | labels")] = "raw",
    rows: Annotated[int, Query(ge=1, le=500)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PreviewOut:
    return service.preview(dataset_id, source, rows, offset)


@router.get("/{dataset_id}/statistics", response_model=StatisticsOut)
def dataset_statistics(dataset_id: str, service: Service) -> StatisticsOut:
    return service.statistics(dataset_id)


@router.get("/{dataset_id}/ground-truth", response_model=GroundTruthOut)
def dataset_ground_truth(dataset_id: str, service: Service) -> GroundTruthOut:
    """Known causal graph and failure episodes (synthetic datasets only; for evaluation)."""
    return service.ground_truth(dataset_id)
