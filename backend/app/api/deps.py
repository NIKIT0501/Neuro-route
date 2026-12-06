"""FastAPI dependencies."""

from functools import lru_cache

from app.core.config import get_settings
from app.data.storage.files import DatasetStorage
from app.database.session import make_engine, make_session_factory
from app.services.anomaly_service import AnomalyService
from app.services.causal_service import CausalService
from app.services.dashboard_service import DashboardService
from app.services.dataset_service import DatasetService
from app.services.intervention_service import InterventionService
from app.services.reliability_service import ReliabilityService


@lru_cache
def get_dataset_service() -> DatasetService:
    settings = get_settings()
    storage = DatasetStorage(settings.data_dir)
    engine = make_engine(settings.resolved_database_url)
    return DatasetService(storage, make_session_factory(engine))


@lru_cache
def get_anomaly_service() -> AnomalyService:
    return AnomalyService(get_dataset_service())


@lru_cache
def get_causal_service() -> CausalService:
    return CausalService(get_anomaly_service())


@lru_cache
def get_intervention_service() -> InterventionService:
    return InterventionService(get_causal_service())


@lru_cache
def get_reliability_service() -> ReliabilityService:
    return ReliabilityService(get_intervention_service())


@lru_cache
def get_dashboard_service() -> DashboardService:
    return DashboardService(get_reliability_service())
