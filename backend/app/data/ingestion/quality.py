"""Data quality report: what is in the dataset and how healthy it is."""

from typing import Any

import pandas as pd
from pydantic import BaseModel

from app.data.preprocessing.cleaning import CleaningReport
from app.data.variables import TIMESTAMP_COLUMN


class TimestampCoverage(BaseModel):
    start: str | None
    end: str | None
    step_seconds: float | None
    expected_steps: int
    observed_unique_steps: int
    coverage: float
    missing_steps: int
    regular: bool


class LeakageChecks(BaseModel):
    label_columns_in_metrics: list[str]
    label_columns_in_features: list[str]
    passed: bool


class DataQualityReport(BaseModel):
    total_observations: int
    raw_rows: int
    n_variables: int
    n_features: int
    n_events: int
    missing_values_raw: dict[str, int]
    missing_values_total_raw: int
    missing_values_after_cleaning: dict[str, int]
    duplicate_records: int
    duplicate_timestamps: int
    timestamp_coverage: TimestampCoverage
    has_labels: bool
    normal_observations: int | None = None
    abnormal_observations: int | None = None
    maintenance_observations: int | None = None
    transition_observations: int | None = None
    scenario_distribution: dict[str, int] | None = None
    event_distribution: dict[str, int]
    outliers_flagged: dict[str, int]
    spikes_corrected: dict[str, int]
    invalid_values_nullified: dict[str, int]
    leakage_checks: LeakageChecks
    validation_warnings: list[str]


def check_leakage(
    metric_columns: list[str], feature_columns: list[str], label_columns: list[str]
) -> LeakageChecks:
    labels = set(label_columns) - {TIMESTAMP_COLUMN}
    in_metrics = sorted(labels & set(metric_columns))
    in_features = sorted(
        {f for f in feature_columns for lab in labels if f == lab or f.startswith(f"{lab}__")}
    )
    return LeakageChecks(label_columns_in_metrics=in_metrics,
                         label_columns_in_features=in_features,
                         passed=not in_metrics and not in_features)


def build_quality_report(
    *,
    raw: pd.DataFrame,
    clean: pd.DataFrame,
    features: pd.DataFrame,
    events: pd.DataFrame,
    cleaning: CleaningReport,
    labels: pd.DataFrame | None,
    label_columns: list[str],
    warnings: list[str],
) -> DataQualityReport:
    value_cols = [c for c in raw.columns if c != TIMESTAMP_COLUMN]
    raw_numeric = raw[value_cols].apply(pd.to_numeric, errors="coerce")
    missing_raw = {c: int(raw_numeric[c].isna().sum()) for c in value_cols if raw_numeric[c].isna().any()}

    parsed = pd.to_datetime(raw[TIMESTAMP_COLUMN], errors="coerce", utc=True).dropna()
    unique_ts = parsed.drop_duplicates().sort_values()
    step = cleaning.step_seconds
    if len(unique_ts) > 1 and step:
        expected = int(round((unique_ts.iloc[-1] - unique_ts.iloc[0]).total_seconds() / step)) + 1
        observed_in_grid = int(((unique_ts - unique_ts.iloc[0]).dt.total_seconds() % step == 0).sum())
    else:
        expected, observed_in_grid = len(unique_ts), len(unique_ts)
    coverage = TimestampCoverage(
        start=unique_ts.iloc[0].tz_localize(None).isoformat() if len(unique_ts) else None,
        end=unique_ts.iloc[-1].tz_localize(None).isoformat() if len(unique_ts) else None,
        step_seconds=step, expected_steps=expected, observed_unique_steps=len(unique_ts),
        coverage=round(min(observed_in_grid / expected, 1.0), 6) if expected else 0.0,
        missing_steps=max(expected - observed_in_grid, 0), regular=observed_in_grid == len(unique_ts),
    )

    normal = abnormal = maintenance = transition = None
    scenario_dist = None
    if labels is not None and not labels.empty:
        lab = labels.drop_duplicates(subset=[TIMESTAMP_COLUMN])
        abnormal_mask = lab["is_abnormal"].astype(bool)
        scen = lab["scenario"].astype(str)
        abnormal = int(abnormal_mask.sum())
        maintenance = int(((scen == "maintenance") & ~abnormal_mask).sum())
        normal = int(((scen == "normal") & ~abnormal_mask).sum())
        transition = int(len(lab) - abnormal - maintenance - normal)
        scenario_dist = {k: int(v) for k, v in scen.value_counts().items()}

    event_dist = {k: int(v) for k, v in events["event_type"].value_counts().items()} if len(events) else {}
    return DataQualityReport(
        total_observations=len(clean), raw_rows=len(raw), n_variables=len(value_cols),
        n_features=features.shape[1], n_events=len(events),
        missing_values_raw=missing_raw, missing_values_total_raw=int(sum(missing_raw.values())),
        missing_values_after_cleaning=cleaning.missing_after_fill,
        duplicate_records=int(raw.duplicated().sum()),
        duplicate_timestamps=int(cleaning.duplicate_timestamps_removed),
        timestamp_coverage=coverage, has_labels=labels is not None,
        normal_observations=normal, abnormal_observations=abnormal,
        maintenance_observations=maintenance, transition_observations=transition,
        scenario_distribution=scenario_dist, event_distribution=event_dist,
        outliers_flagged=cleaning.outliers_flagged, spikes_corrected=cleaning.spikes_corrected,
        invalid_values_nullified=cleaning.invalid_values_nullified,
        leakage_checks=check_leakage(value_cols, list(features.columns), label_columns),
        validation_warnings=warnings,
    )


def to_jsonable(report: DataQualityReport) -> dict[str, Any]:
    return report.model_dump(mode="json")
