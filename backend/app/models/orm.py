"""SQLAlchemy tables (see docs/database_schema.md).

Only dataset metadata lives in SQL for now. Time series stay in files; the
heavy results (quality report, ground truth, scaler) are in the metadata JSON.
"""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    source: Mapped[str] = mapped_column(String(20))  # "synthetic" | "upload"
    status: Mapped[str] = mapped_column(String(20), default="ready")
    seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    n_rows: Mapped[int] = mapped_column(Integer)
    n_variables: Mapped[int] = mapped_column(Integer)
    n_events: Mapped[int] = mapped_column(Integer, default=0)
    start_ts: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    end_ts: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    step_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    has_ground_truth: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)

    variables: Mapped[list["SystemVariable"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan", order_by="SystemVariable.id"
    )
    anomaly_runs: Mapped[list["AnomalyRun"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan", order_by="AnomalyRun.created_at"
    )
    causal_runs: Mapped[list["CausalRun"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan", order_by="CausalRun.created_at"
    )


class SystemVariable(Base):
    __tablename__ = "system_variables"
    __table_args__ = (UniqueConstraint("dataset_id", "name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20))
    unit: Mapped[str] = mapped_column(String(20), default="")
    component: Mapped[str] = mapped_column(String(50), default="")
    min_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    nominal: Mapped[float | None] = mapped_column(Float, nullable=True)
    action_cost: Mapped[float | None] = mapped_column(Float, nullable=True)

    dataset: Mapped[Dataset] = relationship(back_populates="variables")


class AnomalyRun(Base):
    """One execution of the anomaly engine. Result details live in anomalies/{id}.json."""

    __tablename__ = "anomaly_runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="completed")
    methods: Mapped[str] = mapped_column(String(200))  # comma separated
    train_steps: Mapped[int] = mapped_column(Integer)
    n_anomalies: Mapped[int] = mapped_column(Integer, default=0)
    has_evaluation: Mapped[bool] = mapped_column(Boolean, default=False)
    config_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)

    dataset: Mapped[Dataset] = relationship(back_populates="anomaly_runs")


class CausalRun(Base):
    """One execution of causal discovery + root-cause ranking. Details live in causal/{id}.json."""

    __tablename__ = "causal_runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    anomaly_run_id: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(20), default="completed")
    n_edges: Mapped[int] = mapped_column(Integer, default=0)
    n_incidents: Mapped[int] = mapped_column(Integer, default=0)
    has_evaluation: Mapped[bool] = mapped_column(Boolean, default=False)
    config_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)

    dataset: Mapped[Dataset] = relationship(back_populates="causal_runs")


class InterventionScenario(Base):
    """A saved what-if scenario (interventions on one causal run). Details live in interventions/{id}.json."""

    __tablename__ = "intervention_scenarios"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    causal_run_id: Mapped[str] = mapped_column(String(32), index=True)
    name: Mapped[str] = mapped_column(String(120))
    incident_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class SimulationRecord(Base):
    """One stored simulation result (what-if, comparison or optimization). Details live in interventions/{id}.json."""

    __tablename__ = "simulation_records"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    causal_run_id: Mapped[str] = mapped_column(String(32), index=True)
    scenario_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    kind: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(24), default="completed")
    summary: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
