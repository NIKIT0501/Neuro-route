"""Validate -> clean -> engineer features -> scale -> quality report.

Pure functions on DataFrames: no web framework, database or file access.
"""

import io
from dataclasses import dataclass
from typing import Sequence

import pandas as pd

from app.core.errors import BadRequestError, ValidationFailedError
from app.data.ingestion.quality import DataQualityReport, build_quality_report
from app.data.preprocessing.cleaning import (
    CleaningConfig,
    CleaningReport,
    clean_events,
    clean_metrics,
)
from app.data.preprocessing.features import FeatureConfig, build_features
from app.data.preprocessing.scaling import RobustScaler
from app.data.validation.validator import ValidationReport, validate_events, validate_metrics
from app.data.variables import TIMESTAMP_COLUMN, VariableSpec, specs_for_columns

MAX_ROWS = 1_000_000


@dataclass
class PipelineResult:
    clean: pd.DataFrame  # original units, timestamp index
    features: pd.DataFrame  # engineered columns, same index
    outlier_mask: pd.DataFrame
    events: pd.DataFrame
    scaler: RobustScaler
    specs: list[VariableSpec]
    validation: ValidationReport
    events_validation: ValidationReport
    cleaning: CleaningReport
    quality: DataQualityReport

    def processed_table(self) -> pd.DataFrame:
        """Cleaned originals + features, with `timestamp` as a column."""
        return pd.concat([self.clean, self.features], axis=1).reset_index()


def read_csv_bytes(data: bytes, what: str) -> pd.DataFrame:
    """Parse uploaded CSV bytes safely; raises BadRequestError on malformed input."""
    if not data or not data.strip():
        raise BadRequestError(f"The {what} file is empty.")
    try:
        df = pd.read_csv(io.BytesIO(data), nrows=MAX_ROWS + 1, skipinitialspace=True)
    except UnicodeDecodeError as exc:
        raise BadRequestError(f"The {what} file is not valid UTF-8 text.", detail=str(exc)) from exc
    except (pd.errors.ParserError, pd.errors.EmptyDataError, ValueError) as exc:
        raise BadRequestError(f"The {what} file is not a valid CSV.", detail=str(exc)) from exc
    if len(df) > MAX_ROWS:
        raise BadRequestError(f"The {what} file has more than {MAX_ROWS} rows.")
    df.columns = [str(c).strip() for c in df.columns]
    return df


def run_pipeline(
    metrics_raw: pd.DataFrame,
    events_raw: pd.DataFrame | None = None,
    *,
    labels: pd.DataFrame | None = None,
    label_columns: Sequence[str] = (),
    cleaning: CleaningConfig | None = None,
    features: FeatureConfig | None = None,
) -> PipelineResult:
    value_cols = [c for c in metrics_raw.columns if c != TIMESTAMP_COLUMN]
    specs = specs_for_columns(value_cols)

    validation = validate_metrics(metrics_raw, specs=specs)
    events_validation = validate_events(events_raw)
    errors = validation.errors + events_validation.errors
    if errors:
        raise ValidationFailedError(
            "Dataset validation failed.",
            issues=[i.to_dict() for i in errors],
        )

    clean, mask, cleaning_report = clean_metrics(metrics_raw, cleaning, specs)
    feats = build_features(clean, features)
    events = clean_events(events_raw)
    scaler = RobustScaler().fit(clean)

    warnings = [i.message for i in validation.warnings + events_validation.warnings]
    quality = build_quality_report(
        raw=metrics_raw, clean=clean, features=feats, events=events, cleaning=cleaning_report,
        labels=labels, label_columns=list(label_columns), warnings=warnings,
    )
    return PipelineResult(clean, feats, mask, events, scaler, specs, validation,
                          events_validation, cleaning_report, quality)
