"""Fixtures for anomaly tests: small synthetic signals with known injected anomalies."""

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.anomaly.config import AnomalyConfig
from app.anomaly.engine import AnomalyEngine
from app.api.deps import get_anomaly_service, get_dataset_service
from app.main import app
from app.services.anomaly_service import AnomalyService

TRAIN = 300
CORE = ["robust_z", "cusum", "mahalanobis"]


def make_frame(n: int = 1500, cols: tuple[str, ...] = ("a", "b", "c"), seed: int = 0, phi: float = 0.5) -> pd.DataFrame:
    """Stationary AR(1) sensors with unit standard deviation (no operating context)."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2026-01-01", periods=n, freq="60s", name="timestamp")
    data = {}
    for i, c in enumerate(cols):
        e = rng.normal(size=n) * np.sqrt(1 - phi ** 2)
        x = np.zeros(n)
        for t in range(1, n):
            x[t] = phi * x[t - 1] + e[t]
        data[c] = 100 + 10 * i + x
    return pd.DataFrame(data, index=idx)


def make_engine(methods: list[str] | None = None, **kw) -> AnomalyEngine:
    return AnomalyEngine(AnomalyConfig(methods=methods or CORE, train_steps=TRAIN, **kw))


def run_engine(frame: pd.DataFrame, methods: list[str] | None = None, **kw):
    engine = make_engine(methods, **kw).fit(frame)
    return engine, engine.run(frame)


@pytest.fixture()
def frame() -> pd.DataFrame:
    return make_frame()


@pytest.fixture(scope="session")
def default_run(generated, pipeline):
    """Engine run on the default synthetic dataset (core methods)."""
    engine = AnomalyEngine(AnomalyConfig(methods=CORE)).fit(pipeline.clean)
    return engine, engine.run(pipeline.clean, pipeline.features)


@pytest.fixture()
def anomaly_service(service) -> AnomalyService:
    return AnomalyService(service)


@pytest.fixture()
def aclient(service, anomaly_service):
    app.dependency_overrides[get_dataset_service] = lambda: service
    app.dependency_overrides[get_anomaly_service] = lambda: anomaly_service
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
