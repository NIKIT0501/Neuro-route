"""Fixtures for causal tests: a small linear lagged system with known structure.

    u (slow input) -> x (lag 1) -> y (lag 2);  w (input) -> a (lag 1), w -> b (lag 1);  c independent.
a and b are correlated only through the common cause w (the confounding trap).
"""

from datetime import timedelta

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.anomaly.results import Anomaly, AnomalyType, Severity
from app.api.deps import get_anomaly_service, get_causal_service, get_dataset_service
from app.causal.config import CausalConfig
from app.main import app
from app.services.anomaly_service import AnomalyService
from app.services.causal_service import CausalService

START = pd.Timestamp("2026-01-01")
EXO = ["u", "w"]


def make_scm(n: int = 4000, seed: int = 0, x_shift: tuple[int, int, float] | None = None,
             y_gain: float = 0.9, contemporaneous: bool = False) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    def slow(rho: float) -> np.ndarray:
        e = rng.normal(0, 1, n)
        out = np.zeros(n)
        for t in range(1, n):
            out[t] = rho * out[t - 1] + np.sqrt(1 - rho**2) * e[t]
        return out

    u, w = slow(0.97), slow(0.97)
    x, y, a, b, c = (np.zeros(n) for _ in range(5))
    shift = np.zeros(n)
    if x_shift:
        lo, hi, amp = x_shift
        shift[lo:hi] = amp
    for t in range(3, n):
        x[t] = 0.6 * x[t - 1] + 0.8 * u[t - 1] + 0.3 * rng.normal() + shift[t]
        y[t] = 0.5 * y[t - 1] + y_gain * x[t - 2] + 0.3 * rng.normal()
        a[t] = 0.5 * a[t - 1] + 0.8 * w[t - 1] + 0.3 * rng.normal()
        b[t] = 0.5 * b[t - 1] + 0.8 * w[t - 1] + 0.3 * rng.normal()
        c[t] = 0.5 * c[t - 1] + 0.5 * rng.normal()
    if contemporaneous:
        y = 0.8 * x + 0.3 * rng.normal(size=n)
    idx = pd.date_range(START, periods=n, freq="min")
    return pd.DataFrame({"u": u, "x": x, "y": y, "w": w, "a": a, "b": b, "c": c}, index=idx)


def cfg(**kw) -> CausalConfig:
    base = dict(exogenous=EXO, n_bootstrap=10, min_baseline_rows=200)
    base.update(kw)
    return CausalConfig(**base)


def fake_anomaly(index: pd.DatetimeIndex, variable: str, lo: int, hi: int, *, score: float = 20.0, id: int = 1,
                 severity: Severity = Severity.HIGH, method: str = "robust_z") -> Anomaly:
    ts = lambda r: index[r].to_pydatetime()
    return Anomaly(id=id, method=method, variable=variable, anomaly_type=AnomalyType.LEVEL_SHIFT, direction="above",
                   detected_at=ts(lo), onset_at=ts(lo), end_at=ts(hi), peak_at=ts(lo), duration_steps=hi - lo + 1,
                   score=score, threshold=4.0, severity=severity, severity_basis="test", explanation="test")


@pytest.fixture(scope="session")
def scm() -> pd.DataFrame:
    return make_scm()


@pytest.fixture(scope="session")
def scm_fault() -> pd.DataFrame:
    return make_scm(x_shift=(3000, 3300, 8.0), y_gain=3.0)


@pytest.fixture()
def causal_service(anomaly_service) -> CausalService:
    return CausalService(anomaly_service)


@pytest.fixture()
def anomaly_service(service) -> AnomalyService:
    return AnomalyService(service)


@pytest.fixture()
def cclient(service, anomaly_service, causal_service):
    app.dependency_overrides[get_dataset_service] = lambda: service
    app.dependency_overrides[get_anomaly_service] = lambda: anomaly_service
    app.dependency_overrides[get_causal_service] = lambda: causal_service
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
