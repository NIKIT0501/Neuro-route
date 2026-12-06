"""Application configuration loaded from environment variables / .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Typed settings. Values come from the environment or backend/.env."""

    app_name: str = "NeuroRoute"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"
    # Comma-separated list of allowed origins; parsed by `cors_origins_list`.
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    # Phase 2: data layer
    data_dir: Path = BACKEND_DIR / "datasets"
    database_url: str = ""  # empty -> SQLite file under <data_dir>/metadata
    max_upload_mb: int = 25

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{(self.data_dir / 'metadata' / 'neuroroute.db').as_posix()}"

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
