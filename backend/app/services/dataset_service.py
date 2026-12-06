"""Dataset service: generation, upload, storage and registration.

Orchestrates the pure pipeline (app.data.ingestion) with file storage and the
SQL registry. Routes and the CLI both call this class.
"""

import logging
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import select, delete as sa_delete
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import BadRequestError, NotFoundError
from app.data.generators.config import GeneratorConfig
from app.data.generators.industrial import LABEL_COLUMNS, generate
from app.data.ingestion.pipeline import PipelineResult, read_csv_bytes, run_pipeline
from app.data.ingestion.quality import DataQualityReport, to_jsonable
from app.data.preprocessing.scaling import finite_or_none
from app.data.storage.files import DatasetStorage
from app.models.orm import AnomalyRun, CausalRun, Dataset, InterventionScenario, SimulationRecord, SystemVariable
from app.schemas.dataset import (
    DatasetDetail,
    DatasetList,
    DatasetOut,
    GenerateRequest,
    GroundTruthOut,
    PreviewOut,
    StatisticsOut,
    VariableOut,
    VariableStats,
)

logger = logging.getLogger(__name__)

PREVIEW_SOURCES = ("raw", "processed", "events", "labels")
MAX_PREVIEW_ROWS = 500


class DatasetService:
    def __init__(self, storage: DatasetStorage, session_factory: sessionmaker[Session]) -> None:
        self.storage = storage
        self.session_factory = session_factory

    # ------------------------------------------------------------------ create
    def generate(self, request: GenerateRequest) -> DatasetDetail:
        try:
            config = GeneratorConfig(**request.model_dump(exclude={"name"}))
            generated = generate(config)
        except ValueError as exc:  # invalid config, or scenarios do not fit in n_steps
            raise BadRequestError(str(exc)) from exc
        result = run_pipeline(generated.metrics_raw, generated.events,
                              labels=generated.labels, label_columns=LABEL_COLUMNS)

        dataset_id = self.storage.new_id()
        self.storage.write_csv("metrics", dataset_id, generated.metrics_raw)
        self.storage.write_csv("events", dataset_id, generated.events)
        self.storage.write_csv("labels", dataset_id, generated.labels)
        name = request.name or f"Industrial synthetic (seed {config.seed})"
        extra = {"generator": generated.metadata, "ground_truth": generated.ground_truth}
        return self._register(dataset_id, name, "synthetic", config.seed, result, extra)

    def ingest_upload(self, name: str, metrics_bytes: bytes, events_bytes: bytes | None) -> DatasetDetail:
        metrics = read_csv_bytes(metrics_bytes, "metrics")
        events = read_csv_bytes(events_bytes, "events") if events_bytes else None
        result = run_pipeline(metrics, events)  # raises ValidationFailedError on bad input

        dataset_id = self.storage.new_id()
        self.storage.write_csv("metrics", dataset_id, metrics)
        if events is not None:
            self.storage.write_csv("events", dataset_id, events)
        return self._register(dataset_id, name, "upload", None, result, {})

    def _register(self, dataset_id: str, name: str, source: str, seed: int | None,
                  result: PipelineResult, extra: dict[str, Any]) -> DatasetDetail:
        self.storage.write_csv("processed", dataset_id, result.processed_table(), float_format="%.6g")
        quality = result.quality
        created = datetime.now(timezone.utc).replace(tzinfo=None)
        cov = quality.timestamp_coverage
        metadata = {
            "id": dataset_id, "name": name, "source": source, "seed": seed,
            "created_at": created.isoformat(),
            "variables": [self._variable_dict(s) for s in result.specs],
            "quality": to_jsonable(quality),
            "scaler": result.scaler.to_dict(),
            "cleaning": {k: v for k, v in vars(result.cleaning).items()},
            **extra,
        }
        self.storage.write_json(dataset_id, metadata)

        with self.session_factory.begin() as session:
            record = Dataset(
                id=dataset_id, name=name, source=source, status="ready", seed=seed,
                n_rows=quality.total_observations, n_variables=quality.n_variables,
                n_events=quality.n_events,
                start_ts=datetime.fromisoformat(cov.start) if cov.start else None,
                end_ts=datetime.fromisoformat(cov.end) if cov.end else None,
                step_seconds=cov.step_seconds, has_ground_truth="ground_truth" in extra,
                created_at=created,
                variables=[SystemVariable(**v) for v in metadata["variables"]],
            )
            session.add(record)
        logger.info("Registered dataset %s (%s, %d rows)", dataset_id, source, quality.total_observations)
        return self.get(dataset_id)

    @staticmethod
    def _variable_dict(spec: Any) -> dict[str, Any]:
        return {"name": spec.name, "role": spec.role, "unit": spec.unit, "component": spec.component,
                "min_value": finite_or_none(spec.plausible_min), "max_value": finite_or_none(spec.plausible_max),
                "nominal": finite_or_none(spec.nominal), "action_cost": spec.action_cost}

    # -------------------------------------------------------------------- read
    def _record(self, session: Session, dataset_id: str) -> Dataset:
        self.storage.check_id(dataset_id)
        record = session.get(Dataset, dataset_id)
        if record is None:
            raise NotFoundError(f"Dataset '{dataset_id}' was not found.")
        return record

    @staticmethod
    def _out(record: Dataset) -> DatasetOut:
        return DatasetOut(
            id=record.id, name=record.name, source=record.source, status=record.status,
            seed=record.seed, n_rows=record.n_rows, n_variables=record.n_variables,
            n_events=record.n_events, start=record.start_ts, end=record.end_ts,
            step_seconds=record.step_seconds, has_ground_truth=record.has_ground_truth,
            created_at=record.created_at,
        )

    def list_datasets(self) -> DatasetList:
        with self.session_factory() as session:
            rows = session.scalars(select(Dataset).order_by(Dataset.created_at.desc())).all()
            return DatasetList(items=[self._out(r) for r in rows])

    def get(self, dataset_id: str) -> DatasetDetail:
        with self.session_factory() as session:
            record = self._record(session, dataset_id)
            variables = [VariableOut(name=v.name, role=v.role, unit=v.unit, component=v.component,
                                     min_value=v.min_value, max_value=v.max_value,
                                     nominal=v.nominal, action_cost=v.action_cost)
                         for v in record.variables]
            out = self._out(record)
        scenarios = self.storage.read_json(dataset_id).get("generator", {}).get("scenarios", [])
        return DatasetDetail(**out.model_dump(), variables=variables, scenarios=scenarios)

    def preview(self, dataset_id: str, source: str, rows: int, offset: int) -> PreviewOut:
        if source not in PREVIEW_SOURCES:
            raise BadRequestError(f"source must be one of {list(PREVIEW_SOURCES)}.")
        with self.session_factory() as session:
            self._record(session, dataset_id)
        kind = {"raw": "metrics", "processed": "processed", "events": "events", "labels": "labels"}[source]
        if not self.storage.exists(kind, dataset_id):
            raise NotFoundError(f"Dataset '{dataset_id}' has no {source} data.")
        path = self.storage.path(kind, dataset_id)
        rows = max(1, min(rows, MAX_PREVIEW_ROWS))
        offset = max(0, offset)
        with path.open("r", encoding="utf-8") as fh:
            total = max(sum(1 for _ in fh) - 1, 0)
        frame = pd.read_csv(path, skiprows=range(1, offset + 1), nrows=rows)
        return PreviewOut(dataset_id=dataset_id, source=source, columns=list(frame.columns),
                          rows=self._json_rows(frame), offset=offset, total_rows=total)

    @staticmethod
    def _json_rows(frame: pd.DataFrame) -> list[list[Any]]:
        """JSON-safe rows: NaN/inf become null."""
        safe = frame.astype(object)
        for col in frame.columns:
            if pd.api.types.is_float_dtype(frame[col]):
                safe.loc[~np.isfinite(frame[col].to_numpy(dtype=float)), col] = None
        return safe.where(frame.notna(), None).values.tolist()

    def statistics(self, dataset_id: str) -> StatisticsOut:
        with self.session_factory() as session:
            record = self._record(session, dataset_id)
            variables = {v.name: v.unit for v in record.variables}
        metadata = self.storage.read_json(dataset_id)
        frame = self.storage.read_csv("processed", dataset_id, usecols=list(variables))
        stats: dict[str, VariableStats] = {}
        for col, unit in variables.items():
            x = frame[col]
            stats[col] = VariableStats(
                unit=unit, count=int(x.count()), missing=int(x.isna().sum()),
                mean=finite_or_none(x.mean()), std=finite_or_none(x.std()), min=finite_or_none(x.min()),
                p25=finite_or_none(x.quantile(0.25)), median=finite_or_none(x.median()),
                p75=finite_or_none(x.quantile(0.75)), max=finite_or_none(x.max()),
            )
        return StatisticsOut(dataset_id=dataset_id, variables=stats,
                             quality=DataQualityReport.model_validate(metadata["quality"]))

    def ground_truth(self, dataset_id: str) -> GroundTruthOut:
        with self.session_factory() as session:
            self._record(session, dataset_id)
        truth = self.storage.read_json(dataset_id).get("ground_truth")
        if truth is None:
            raise NotFoundError(f"Dataset '{dataset_id}' has no ground truth (it is not synthetic).")
        return GroundTruthOut(dataset_id=dataset_id, **truth)

    def delete(self, dataset_id: str) -> None:
        with self.session_factory.begin() as session:
            record = self._record(session, dataset_id)
            run_ids = [r.id for r in session.scalars(select(AnomalyRun).where(AnomalyRun.dataset_id == dataset_id))]
            causal_ids = [r.id for r in session.scalars(select(CausalRun).where(CausalRun.dataset_id == dataset_id))]
            iv_ids = [r.id for r in session.scalars(select(InterventionScenario).where(InterventionScenario.dataset_id == dataset_id))]
            iv_ids += [r.id for r in session.scalars(select(SimulationRecord).where(SimulationRecord.dataset_id == dataset_id))]
            for model in (InterventionScenario, SimulationRecord):  # no ORM cascade (and SQLite does not enforce FK cascades)
                session.execute(sa_delete(model).where(model.dataset_id == dataset_id))
            session.delete(record)
        for item_id in iv_ids:
            self.storage.delete_intervention(item_id)
        for run_id in run_ids:
            self.storage.delete_run(run_id)
        for run_id in causal_ids:
            self.storage.delete_causal(run_id)
        self.storage.delete(dataset_id)
