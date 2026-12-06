"""Configuration for causal discovery and root-cause ranking (all knobs validated, all defaults documented)."""

from pydantic import BaseModel, Field, field_validator, model_validator


class RootCauseWeights(BaseModel):
    """Weights of the transparent root-cause score; they are normalised to sum to 1."""

    mechanism_shift: float = Field(0.5, ge=0)
    onset_precedence: float = Field(0.2, ge=0)
    downstream_coverage: float = Field(0.3, ge=0)

    @model_validator(mode="after")
    def _positive_total(self) -> "RootCauseWeights":
        if self.mechanism_shift + self.onset_precedence + self.downstream_coverage <= 0:
            raise ValueError("At least one root-cause weight must be positive.")
        return self

    def normalised(self) -> tuple[float, float, float]:
        t = self.mechanism_shift + self.onset_precedence + self.downstream_coverage
        return self.mechanism_shift / t, self.onset_precedence / t, self.downstream_coverage / t


class CausalConfig(BaseModel):
    # --- data selection -------------------------------------------------------------------
    variables: list[str] | None = Field(None, description="Subset of metric columns; default: all.")
    baseline_pad_steps: int = Field(120, ge=0, description="Rows around each Phase 3 anomaly excluded from fitting.")
    min_baseline_rows: int = Field(400, ge=100, description="Minimum clean rows needed to attempt discovery.")
    max_baseline_rows: int | None = Field(None, ge=100, description="Optional cap (earliest rows are kept).")
    # --- domain knowledge (separate from learned structure; never the ground truth) ----------
    exogenous: list[str] = Field(default_factory=lambda: ["load_setpoint_pct", "ambient_temp_c"],
                                 description="Plant inputs: may cause others, may not be caused by sensors.")
    forbidden_edges: list[tuple[str, str]] = Field(default_factory=list, description="(source, target) pairs to exclude.")
    # --- discovery -----------------------------------------------------------------------------
    max_lag: int = Field(3, ge=1, le=10)
    include_contemporaneous: bool = True
    alpha_screen: float = Field(0.2, gt=0, lt=1, description="Liberal significance level for PC1 screening.")
    alpha_mci: float = Field(0.001, gt=0, lt=1, description="Significance level for the final conditional test.")
    screen_strength: float = Field(0.03, ge=0, lt=1, description="PC1 also drops candidates whose |partial correlation| is below this.")
    min_strength: float = Field(0.05, ge=0, lt=1, description="Minimum |partial correlation| to keep an edge.")
    max_conditioning: int = Field(4, ge=0, le=8)
    ridge: float = Field(1e-6, gt=0)
    # --- confidence ----------------------------------------------------------------------------
    n_bootstrap: int = Field(30, ge=0, le=300)
    block_length: int = Field(100, ge=5)
    supported_confidence: float = Field(0.7, gt=0, le=1)
    tentative_confidence: float = Field(0.4, ge=0, le=1)
    seed: int = 42
    # --- root cause ----------------------------------------------------------------------------
    incident_gap_steps: int = Field(120, ge=1, description="Anomalies closer than this are merged into one incident.")
    min_incident_steps: int = Field(5, ge=1, description="Incidents spanning fewer rows are treated as transient glitches, not failures.")
    min_incident_severity: str = Field("MEDIUM", description="Anomalies below this severity are ignored.")
    min_shift_z: float = Field(1.5, ge=0, description="A candidate root cause must deviate at least this many robust SD from what its discovered causes predict (75th percentile over its anomaly window).")
    shift_saturation: float = Field(8.0, gt=0, description="Residual |z| at which the mechanism-shift score reaches 1.")
    onset_tolerance_steps: int = Field(10, ge=0)
    weights: RootCauseWeights = Field(default_factory=RootCauseWeights)
    min_candidate_score: float = Field(0.15, ge=0, le=1)
    top_k: int = Field(5, ge=1, le=20)

    @field_validator("min_incident_severity")
    @classmethod
    def _sev(cls, v: str) -> str:
        v = v.upper()
        if v not in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}:
            raise ValueError("min_incident_severity must be LOW, MEDIUM, HIGH or CRITICAL.")
        return v

    @model_validator(mode="after")
    def _check(self) -> "CausalConfig":
        if self.tentative_confidence > self.supported_confidence:
            raise ValueError("tentative_confidence must not exceed supported_confidence.")
        if self.variables is not None and len(set(self.variables)) < 3:
            raise ValueError("At least 3 distinct variables are needed for causal discovery.")
        return self
