"""Fixtures for the reliability tests: reuse the intervention session dataset/causal run and add the reliability service."""

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_dashboard_service, get_reliability_service
from app.main import app
from app.services.dashboard_service import DashboardService
from app.services.reliability_service import ReliabilityService
from tests.intervention.conftest import env  # noqa: F401  (session fixture: dataset seed 11 + causal run)


@pytest.fixture(scope="session")
def rel(env):  # noqa: F811
    return ReliabilityService(env.iv)


@pytest.fixture()
def client(env, rel):  # noqa: F811
    app.dependency_overrides.update(env.overrides)
    app.dependency_overrides[get_reliability_service] = lambda: rel
    dash = DashboardService(rel)
    app.dependency_overrides[get_dashboard_service] = lambda: dash
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
