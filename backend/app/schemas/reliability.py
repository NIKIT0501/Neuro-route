"""Schemas of the reliability endpoints (Phase 6)."""

from pydantic import BaseModel, Field

from app.intervention.config import FullConfig
from app.intervention.interventions import InterventionSpec
from app.reliability.confidence import ReliabilityConfig


class RecommendationAssessRequest(BaseModel):
    incident_id: str | None = None
    config: FullConfig = Field(default_factory=FullConfig)
    scenario: list[InterventionSpec] | None = Field(
        None, description="Assess this user-defined scenario instead of the optimizer's recommendation.")
    stability_seeds: int = Field(0, ge=0, le=5, description="Re-run the optimizer with this many other ensemble seeds "
                                 "and measure whether the same option is selected (slower).")
    reliability: ReliabilityConfig = Field(default_factory=ReliabilityConfig)
