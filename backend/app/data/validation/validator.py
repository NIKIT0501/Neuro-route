"""Input validation for metric and event tables.

Validation never mutates data. It reports issues; the pipeline decides what to do:
errors stop ingestion, warnings are repaired or flagged during cleaning.
"""

from dataclasses import dataclass, field
from typing import Any, Sequence

import numpy as np
import pandas as pd

from app.data.variables import TIMESTAMP_COLUMN, VariableSpec

MIN_ROWS = 20
MAX_COLUMNS = 500
HIGH_MISSING_FRACTION = 0.2
IRREGULAR_STEP_FRACTION = 0.05
VALID_SEVERITIES = {"low", "medium", "high", "critical"}
EVENT_REQUIRED = ("timestamp", "event_type")
EVENT_OPTIONAL = ("component", "severity", "description")


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    level: str  # "error" | "warning"
    message: str
    column: str | None = None
    count: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "level": self.level, "message": self.message,
                "column": self.column, "count": self.count}


@dataclass
class ValidationReport:
    issues: list[ValidationIssue] = field(default_factory=list)

    def add(self, code: str, level: str, message: str, column: str | None = None,
            count: int | None = None) -> None:
        self.issues.append(ValidationIssue(code, level, message, column, count))

    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.level == "error"]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.level == "warning"]

    @property
    def is_valid(self) -> bool:
        return not self.errors


def validate_metrics(
    df: pd.DataFrame,
    *,
    specs: Sequence[VariableSpec] | None = None,
    required_columns: Sequence[str] = (TIMESTAMP_COLUMN,),
) -> ValidationReport:
    report = ValidationReport()
    if df is None or df.empty:
        report.add("empty_dataset", "error", "The dataset contains no rows.")
        return report
    if df.shape[1] > MAX_COLUMNS:
        report.add("too_many_columns", "error", f"More than {MAX_COLUMNS} columns.", count=df.shape[1])
        return report

    missing = [c for c in required_columns if c not in df.columns]
    for col in missing:
        report.add("missing_required_column", "error", f"Required column '{col}' is missing.", column=col)
    if TIMESTAMP_COLUMN in missing:
        return report

    value_cols = [c for c in df.columns if c != TIMESTAMP_COLUMN]
    if not value_cols:
        report.add("no_variables", "error", "No variable columns besides 'timestamp'.")
    if len(df) < MIN_ROWS:
        report.add("too_few_rows", "error", f"At least {MIN_ROWS} rows are required.", count=len(df))

    _check_timestamps(df, report)
    _check_values(df, value_cols, specs, report)

    dup_rows = int(df.duplicated().sum())
    if dup_rows:
        report.add("duplicate_rows", "warning", f"{dup_rows} fully duplicated rows.", count=dup_rows)
    return report


def _check_timestamps(df: pd.DataFrame, report: ValidationReport) -> None:
    parsed = pd.to_datetime(df[TIMESTAMP_COLUMN], errors="coerce", utc=True)
    bad = int(parsed.isna().sum())
    if bad:
        report.add("invalid_timestamps", "error", f"{bad} timestamps could not be parsed.",
                   column=TIMESTAMP_COLUMN, count=bad)
        return
    dup = int(parsed.duplicated().sum())
    if dup:
        report.add("duplicate_timestamps", "warning", f"{dup} duplicated timestamps.",
                   column=TIMESTAMP_COLUMN, count=dup)
    if not parsed.is_monotonic_increasing:
        report.add("unsorted_timestamps", "warning", "Timestamps are not sorted; they will be sorted.",
                   column=TIMESTAMP_COLUMN)
    diffs = parsed.drop_duplicates().sort_values().diff().dropna()
    if len(diffs) > 1:
        step = diffs.median()
        irregular = int((diffs != step).sum())
        if irregular / len(diffs) > IRREGULAR_STEP_FRACTION:
            report.add("irregular_sampling", "warning",
                       "Sampling interval is irregular for more than 5% of steps.", count=irregular)


def _check_values(df: pd.DataFrame, cols: list[str], specs: Sequence[VariableSpec] | None,
                  report: ValidationReport) -> None:
    spec_by_name = {s.name: s for s in specs or []}
    for col in cols:
        original = df[col]
        numeric = pd.to_numeric(original, errors="coerce")
        non_numeric = int((numeric.isna() & original.notna()
                           & (original.astype(str).str.strip() != "")).sum())
        if non_numeric:
            level = "error" if non_numeric / len(df) > 0.5 else "warning"
            report.add("non_numeric_values", level,
                       f"{non_numeric} non-numeric values in '{col}'.", column=col, count=non_numeric)
        if numeric.isna().all():
            report.add("all_missing", "error", f"Column '{col}' has no usable values.", column=col)
            continue
        inf = int(np.isinf(numeric.to_numpy(dtype=float, na_value=np.nan)).sum())
        if inf:
            report.add("infinite_values", "warning", f"{inf} infinite values in '{col}'.", column=col, count=inf)
        miss_frac = float(numeric.isna().mean())
        if miss_frac > HIGH_MISSING_FRACTION:
            report.add("high_missing_rate", "warning",
                       f"'{col}' is {miss_frac:.0%} missing.", column=col, count=int(numeric.isna().sum()))
        if numeric.nunique(dropna=True) <= 1:
            report.add("constant_column", "warning", f"'{col}' is constant.", column=col)
        spec = spec_by_name.get(col)
        if spec is not None:
            finite = numeric.replace([np.inf, -np.inf], np.nan)
            out = int(((finite < spec.plausible_min) | (finite > spec.plausible_max)).sum())
            if out:
                report.add("out_of_range", "warning",
                           f"{out} values of '{col}' outside plausible range "
                           f"[{spec.plausible_min}, {spec.plausible_max}] {spec.unit}.",
                           column=col, count=out)


def validate_events(df: pd.DataFrame | None) -> ValidationReport:
    report = ValidationReport()
    if df is None:
        return report
    for col in EVENT_REQUIRED:
        if col not in df.columns:
            report.add("missing_required_column", "error", f"Events file needs a '{col}' column.", column=col)
    if not report.is_valid:
        return report
    parsed = pd.to_datetime(df["timestamp"], errors="coerce", utc=True)
    bad = int(parsed.isna().sum())
    if bad:
        report.add("invalid_timestamps", "warning", f"{bad} events with unparseable timestamps will be dropped.",
                   column="timestamp", count=bad)
    if "severity" in df.columns:
        sev = df["severity"].dropna().astype(str).str.lower()
        unknown = int((~sev.isin(VALID_SEVERITIES)).sum())
        if unknown:
            report.add("unknown_severity", "warning",
                       f"{unknown} events have a severity outside {sorted(VALID_SEVERITIES)}.",
                       column="severity", count=unknown)
    return report
