"""Shared fixtures. The default dataset is generated once per test session."""

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_dataset_service
from app.data.generators.config import GeneratorConfig
from app.data.generators.industrial import LABEL_COLUMNS, GeneratedDataset, generate
from app.data.ingestion.pipeline import PipelineResult, run_pipeline
from app.data.storage.files import DatasetStorage
from app.database.session import make_engine, make_session_factory
from app.main import app
from app.services.dataset_service import DatasetService


@pytest.fixture(scope="session")
def generated() -> GeneratedDataset:
    return generate(GeneratorConfig(seed=42))


@pytest.fixture(scope="session")
def pipeline(generated: GeneratedDataset) -> PipelineResult:
    return run_pipeline(generated.metrics_raw, generated.events,
                        labels=generated.labels, label_columns=LABEL_COLUMNS)


@pytest.fixture()
def service(tmp_path) -> DatasetService:
    engine = make_engine("sqlite://")  # isolated in-memory database
    return DatasetService(DatasetStorage(tmp_path), make_session_factory(engine))


@pytest.fixture()
def client(service: DatasetService):
    app.dependency_overrides[get_dataset_service] = lambda: service
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
