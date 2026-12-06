"""Configuration for the anomaly detection engine. Every threshold is a parameter."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

Method = Literal["robust_z", "cusum", "mahalanobis", "iforest"]
ALL_METHODS: tuple[str, ...] = ("robust_z", "cusum", "mahalanobis", "iforest")
DEFAULT_METHODS: tuple[str, ...] = ("robust_z", "cusum", "mahalanobis")  # numpy-only


class SeverityThresholds(BaseModel):
    """Severity from how far the evidence exceeds the alarm threshold.

    ratio = peak score / alarm threshold (1.0 = just alarming). Severity measures
    how unusual the behaviour is - it is NOT a probability of failure.
    """

    medium: float = Field(2.0, gt=1.0)
    high: float = Field(4.0, gt=1.0)
    critical: float = Field(8.0, gt=1.0)
    persistence_steps: int = Field(60, ge=1, description="Episodes at least this long are escalated one level.")

    @model_validator(mode="after")
    def _ordered(self) -> "SeverityThresholds":
        if not self.medium < self.high < self.critical:
            raise ValueError("Severity thresholds must satisfy medium < high < critical.")
        return self


class AnomalyConfig(BaseModel):
    # --- training (baseline) window -------------------------------------------------
    train_steps: int | None = Field(
        None, ge=50, description="Rows used to fit baselines (from the start). Default: max(100, 5% of rows).")
    methods: list[Method] = Field(default_factory=lambda: list(DEFAULT_METHODS), min_length=1)
    seed: int = Field(42, ge=0)

    # --- operating-context baseline -------------------------------------------------
    context_variables: list[str] = Field(
        default_factory=lambda: ["load_setpoint_pct", "ambient_temp_c"],
        description="Plant inputs that define the operating context (commanded load, weather). "
                    "Columns not present in the data are ignored. Never include sensors that can fail.")
    baseline_window: int = Field(60, ge=5, description="Rolling baseline length for the context variables themselves.")
    context_windows: list[int] = [1, 5, 20]
    ridge_alpha: float = Field(10.0, ge=0.0)
    calibration_fraction: float = Field(0.4, ge=0.0, lt=0.8, description="Share of the training window held out to measure "
                                        "out-of-sample residual spread (in-sample residuals are too optimistic).")
    context_margin: float = Field(0.0, ge=0.0, description="Allowed excursion beyond the training range of a context variable, "
                                  "as a fraction of that range ...")
    context_margin_std: float = Field(6.0, ge=0.0, description="... plus this many training standard deviations. The baseline "
                                      "is only trusted near the operating conditions it was fitted on; a planned shutdown "
                                      "(load -> 0) falls far outside, ordinary load changes inside.")
    context_settle_steps: int = Field(60, ge=0, description="Alarms stay suppressed this long after the context returns to the baseline range (baselines need to refill).")

    # --- robust z-score -------------------------------------------------------------
    point_z: float = Field(8.0, gt=0, description="A single reading this many robust sigmas away is an alarm.")
    sustained_z: float = Field(4.0, gt=0, description="Deviation level that must persist ...")
    sustained_steps: int = Field(3, ge=1, description="... for this many consecutive readings.")
    clear_ratio: float = Field(0.5, gt=0, le=1.0, description="Hysteresis: a sustained alarm ends only when |z| falls below "
                                                              "clear_ratio x sustained_z (stops marginal shifts fragmenting).")

    # --- CUSUM ----------------------------------------------------------------------
    cusum_k: float = Field(1.5, ge=0, description="Slack (reference value) in whitened sigmas; tuned for shifts >= ~3 sigma.")
    cusum_h: float = Field(20.0, gt=0, description="Decision threshold.")
    cusum_clip: float = Field(5.0, gt=0, description="Per-step z is clipped so one spike cannot trigger CUSUM alone.")
    cusum_cap_factor: float = Field(3.0, ge=1.0, description="Statistic is capped at cap*h so alarms end soon after recovery.")

    # --- multivariate ---------------------------------------------------------------
    multivariate_window: int = Field(5, ge=1)
    multivariate_factor: float = Field(2.0, gt=0, description="Threshold = factor x 99.9th training percentile of the score.")
    multivariate_steps: int = Field(3, ge=1)
    iforest_trees: int = Field(100, ge=10)
    iforest_factor: float = Field(1.1, gt=0, description="Isolation-forest scores are bounded, so the margin is small.")

    # --- events ---------------------------------------------------------------------
    merge_gap: int = Field(5, ge=0, description="Alarms separated by <= this many steps form one anomaly.")
    max_point_steps: int = Field(2, ge=1, description="Episodes this short are classified as spikes/drops.")
    onset_z: float = Field(2.0, gt=0, description="Onset is traced back while |z| stays above this.")
    max_onset_lookback: int = Field(120, ge=1)
    severity: SeverityThresholds = Field(default_factory=SeverityThresholds)

    @model_validator(mode="after")
    def _checks(self) -> "AnomalyConfig":
        if len(set(self.methods)) != len(self.methods):
            raise ValueError("Duplicate methods.")
        if any(w < 1 for w in self.context_windows):
            raise ValueError("context_windows must be >= 1.")
        if self.sustained_z > self.point_z:
            raise ValueError("sustained_z must not exceed point_z.")
        return self
