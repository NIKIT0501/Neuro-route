"""Configuration for the synthetic data generator."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.data.generators.faults import SCENARIO_NAMES


class GeneratorConfig(BaseModel):
    seed: int = Field(42, ge=0, le=2**32 - 1)
    n_steps: int = Field(10_000, ge=2_000, le=500_000, description="Observed rows (before duplicates).")
    step_seconds: int = Field(60, ge=1, le=3_600, description="Sampling interval.")
    start: datetime = datetime(2026, 1, 1)  # naive, interpreted as UTC
    scenarios: list[str] | None = Field(None, description="Subset of scenario names; None = all.")

    inject_quality_issues: bool = True
    missing_rate: float = Field(0.004, ge=0.0, le=0.2)
    spike_rate: float = Field(0.001, ge=0.0, le=0.05)
    n_duplicate_rows: int = Field(5, ge=0, le=1_000)
    gap_lengths: tuple[int, ...] = (3, 4, 5, 20)
    ambient_shift_c: float = Field(0.0, ge=-15.0, le=15.0, description="Sudden, persistent shift of the true ambient temperature (distribution-shift test). 0 = off.")
    ambient_shift_at: float = Field(0.5, ge=0.0, le=1.0, description="Fraction of the observed rows after which the shift starts.")

    @field_validator("scenarios")
    @classmethod
    def _known_scenarios(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return value
        unknown = sorted(set(value) - set(SCENARIO_NAMES))
        if unknown:
            raise ValueError(f"Unknown scenarios {unknown}. Valid: {list(SCENARIO_NAMES)}")
        return value
