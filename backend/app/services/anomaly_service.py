"""Anomaly service: loads a dataset, runs the engine, persists and serves results.

The engine itself (app.anomaly) is pure; this class owns I/O, the run registry and the
only place where labels are read (for evaluation, after detection has finished).
"""

import logging
from collections import Counter
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sqlalchemy import select

from app.anomaly.engine import AnomalyEngine, EngineError
from app.anomaly.evaluation import EvaluationReport, evaluate
from app.anomaly.results import AnomalyReport, Severity
from app.core.errors import BadRequestError, NotFoundError
from app.data.variables import TIMESTAMP_COLUMN
from app.models.orm import AnomalyRun
from app.schemas.anomaly import (
    AnomalyPage,
    AnomalyRunDetail,
    AnomalyRunList,
    AnomalyRunOut,
    AnomalyStatistics,
    DetectRequest,
    MethodCount,
)
from app.services.dataset_service import DatasetService

logger = logging.getLogger(__name__)
SORT_KEYS = ("time", "severity", "score")


class AnomalyService:
    def __init__(self, datasets: DatasetService) -> None:
        self.datasets = datasets
        self.storage = datasets.storage
        self.session_factory = datasets.session_factory

    # ------------------------------------------------------------------ loading
    def _load(self, dataset_id: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame | None, float | None]:
        detail = self.datasets.get(dataset_id)  # 404 if unknown / malformed id
        processed = self.storage.read_csv("processed", dataset_id)
        processed[TIMESTAMP_COLUMN] = pd.to_datetime(processed[TIMESTAMP_COLUMN])
        processed = processed.set_index(TIMESTAMP_COLUMN).sort_index()
        metric_cols = [v.name for v in detail.variables if v.name in processed.columns]
        frame, features = processed[metric_cols], processed.drop(columns=metric_cols)
        labels = None
        if detail.has_ground_truth and self.storage.exists("labels", dataset_id):
            raw = self.storage.read_csv("labels", dataset_id)
            raw[TIMESTAMP_COLUMN] = pd.to_datetime(raw[TIMESTAMP_COLUMN])
            aligned = raw.drop_duplicates(TIMESTAMP_COLUMN).set_index(TIMESTAMP_COLUMN).reindex(frame.index)
            labels = aligned if aligned["is_abnormal"].notna().all() else None
        return frame, features, labels, detail.step_seconds

    # --------------------------------------------------------------------- run
    def detect(self, dataset_id: str, request: DetectRequest) -> AnomalyRunDetail:
        frame, features, labels, step_seconds = self._load(dataset_id)
        engine = AnomalyEngine(request.config)
        try:
            engine.fit(frame)
            run = engine.run(frame, features)
        except EngineError as exc:
            raise BadRequestError(str(exc)) from exc

        evaluation: EvaluationReport | None = None
        if request.evaluate and labels is not None:  # labels enter only here, after detection
            evaluation = evaluate(run.row_alarms, labels.reset_index(drop=True), run.train_end, step_seconds,
                                  request.config.merge_gap)

        run_id = self.storage.new_run_id()
        config = request.config.model_copy(update={"train_steps": engine.train_steps})
        created = datetime.now(timezone.utc).replace(tzinfo=None)
        payload = {"report": run.report.model_dump(mode="json"),
                   "evaluation": evaluation.model_dump(mode="json") if evaluation else None,
                   "config": config.model_dump(mode="json")}
        self.storage.write_run(run_id, payload)
        with self.session_factory.begin() as session:
            session.add(AnomalyRun(
                id=run_id, dataset_id=dataset_id, status="completed", methods=",".join(run.report.methods),
                train_steps=engine.train_steps, n_anomalies=len(run.report.anomalies),
                has_evaluation=evaluation is not None, config_json=config.model_dump_json(), created_at=created))
        logger.info("Anomaly run %s on %s: %d anomalies", run_id, dataset_id, len(run.report.anomalies))
        return self.get_run(run_id)

    # -------------------------------------------------------------------- read
    def _record(self, run_id: str) -> AnomalyRun:
        self.storage.run_path(run_id)  # validates the id format
        with self.session_factory() as session:
            record = session.get(AnomalyRun, run_id)
            if record is None:
                raise NotFoundError(f"Anomaly run '{run_id}' was not found.")
            session.expunge(record)
            return record

    @staticmethod
    def _out(record: AnomalyRun) -> AnomalyRunOut:
        return AnomalyRunOut(run_id=record.id, dataset_id=record.dataset_id, status=record.status,
                             methods=record.methods.split(","), train_steps=record.train_steps,
                             n_anomalies=record.n_anomalies, has_evaluation=record.has_evaluation,
                             created_at=record.created_at)

    def list_runs(self, dataset_id: str) -> AnomalyRunList:
        self.datasets.get(dataset_id)
        with self.session_factory() as session:
            rows = session.scalars(select(AnomalyRun).where(AnomalyRun.dataset_id == dataset_id)
                                   .order_by(AnomalyRun.created_at.desc())).all()
            return AnomalyRunList(items=[self._out(r) for r in rows])

    def _report(self, run_id: str) -> tuple[AnomalyReport, dict]:
        self._record(run_id)
        data = self.storage.read_run(run_id)
        return AnomalyReport.model_validate(data["report"]), data

    def get_run(self, run_id: str) -> AnomalyRunDetail:
        record = self._record(run_id)
        report, data = self._report(run_id)
        return AnomalyRunDetail(
            **self._out(record).model_dump(), config=data["config"], thresholds=report.thresholds,
            train_start=report.train_start, train_end=report.train_end, monitored_rows=report.monitored_rows,
            skipped_missing_rows=report.skipped_missing_rows, out_of_context_rows=report.out_of_context_rows,
            notes=report.notes)

    def anomalies(self, run_id: str, *, severity: list[Severity] | None, min_severity: Severity | None,
                  variable: str | None, method: str | None, anomaly_type: str | None,
                  start: datetime | None, end: datetime | None, sort: str, limit: int, offset: int) -> AnomalyPage:
        if sort not in SORT_KEYS:
            raise BadRequestError(f"Unknown sort '{sort}'. Use one of {list(SORT_KEYS)}.")
        if start and end and start > end:
            raise BadRequestError("'start' must not be later than 'end'.")
        report, _ = self._report(run_id)
        items = report.anomalies
        if severity:
            items = [a for a in items if a.severity in severity]
        if min_severity:
            items = [a for a in items if a.severity.rank >= min_severity.rank]
        if variable:
            items = [a for a in items if a.variable == variable]
        if method:
            items = [a for a in items if a.method == method]
        if anomaly_type:
            items = [a for a in items if a.anomaly_type.value == anomaly_type]
        if start:
            items = [a for a in items if a.end_at >= start]
        if end:
            items = [a for a in items if a.onset_at <= end]
        if sort == "severity":
            items = sorted(items, key=lambda a: (-a.severity.rank, -a.score))
        elif sort == "score":
            items = sorted(items, key=lambda a: -a.score)
        else:
            items = sorted(items, key=lambda a: (a.detected_at, a.id))
        return AnomalyPage(run_id=run_id, total=len(items), limit=limit, offset=offset,
                           items=items[offset: offset + limit])

    def statistics(self, run_id: str) -> AnomalyStatistics:
        report, _ = self._report(run_id)
        items = report.anomalies
        by_method = []
        for m in report.methods:
            mine = [a for a in items if a.method == m]
            by_method.append(MethodCount(
                method=m, n_anomalies=len(mine),
                by_severity={s.value: sum(a.severity is s for a in mine) for s in Severity},
                total_anomalous_steps=int(sum(a.duration_steps for a in mine))))
        times = [a.detected_at for a in items]
        return AnomalyStatistics(
            run_id=run_id, total=len(items),
            by_severity={s.value: sum(a.severity is s for a in items) for s in Severity},
            by_method=by_method, by_variable=dict(Counter(a.variable for a in items).most_common()),
            by_type=dict(Counter(a.anomaly_type.value for a in items)),
            first_detected_at=min(times) if times else None, last_detected_at=max(times) if times else None,
            mean_duration_steps=float(np.mean([a.duration_steps for a in items])) if items else None)

    def evaluation(self, run_id: str) -> EvaluationReport:
        _, data = self._report(run_id)
        if not data.get("evaluation"):
            raise NotFoundError("This run has no evaluation: the dataset has no ground-truth labels, "
                                "or the run was started with evaluate=false.")
        return EvaluationReport.model_validate(data["evaluation"])



