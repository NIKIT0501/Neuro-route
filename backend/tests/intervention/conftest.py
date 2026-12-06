"""Fixtures for the intervention tests.

One synthetic dataset (seed 11, 6000 steps) and one causal run are built once per session through the real services.
Incidents: incident_1 = cooling degradation (root coolant_flow_lpm), incident_2 = hydraulic pressure loss,
incident_3 = multi-fault. Ground truth is used only by the evaluation tests, after the engine has answered.
"""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_anomaly_service, get_causal_service, get_dataset_service, get_intervention_service
from app.data.generators.config import GeneratorConfig
from app.data.generators.industrial import generate
from app.data.storage.files import DatasetStorage
from app.database.session import make_engine, make_session_factory
from app.intervention.config import FullConfig, OptimizerConfig, SimulationConfig
from app.main import app
from app.services.anomaly_service import AnomalyService
from app.services.causal_service import CausalService
from app.services.dataset_service import DatasetService
from app.services.intervention_service import InterventionService

DS = "/api/v1/datasets"
CR = "/api/v1/causal-runs"
API = "/api/v1"


def fast_config(**kw) -> FullConfig:
    cfg = FullConfig(optimizer=OptimizerConfig(grid_points=21, pair_grid=5, top_pairs=2),
                     simulation=SimulationConfig(ensemble_size=15))
    for k, v in kw.items():
        setattr(cfg, k, v)
    return cfg


@pytest.fixture(scope="session")
def env(tmp_path_factory):
    root = tmp_path_factory.mktemp("iv")
    sess = make_session_factory(make_engine("sqlite://"))
    ds = DatasetService(DatasetStorage(root), sess)
    an = AnomalyService(ds)
    ca = CausalService(an)
    iv = InterventionService(ca)
    overrides = {get_dataset_service: lambda: ds, get_anomaly_service: lambda: an, get_causal_service: lambda: ca,
                 get_intervention_service: lambda: iv}
    app.dependency_overrides.update(overrides)
    try:
        client = TestClient(app)
        dataset_id = client.post(f"{DS}/generate", json={"seed": 11, "n_steps": 6000}).json()["id"]
        run = client.post(f"{DS}/{dataset_id}/causal-runs", json={"evaluate": False})
        assert run.status_code == 201, run.text
        run_id = run.json()["run_id"]
        truth = generate(GeneratorConfig(seed=11, n_steps=6000))  # same seed -> same data; ONLY for evaluation tests
    finally:
        app.dependency_overrides.clear()
    return SimpleNamespace(ds=ds, an=an, ca=ca, iv=iv, overrides=overrides, dataset_id=dataset_id, run_id=run_id, truth=truth,
                           storage=ds.storage)


@pytest.fixture()
def ivclient(env):
    app.dependency_overrides.update(env.overrides)
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture(scope="session")
def engine(env):
    """Engine anchored in the cooling incident, with a small ensemble for speed."""
    return env.iv.engine(env.run_id, fast_config(), "incident_1")


@pytest.fixture(scope="session")
def optimum(engine):
    from app.intervention.optimizer import optimize
    return optimize(engine)
