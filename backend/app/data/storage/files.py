"""File storage for datasets: raw / processed / metadata folders.

Layout under `root`:
    raw/{id}_metrics.csv      raw metrics exactly as generated/uploaded
    raw/{id}_events.csv       event log
    raw/{id}_labels.csv       failure labels (evaluation only, synthetic data)
    processed/{id}_processed.csv   cleaned originals + engineered features
    metadata/{id}.json        dataset metadata, ground truth, quality report, scaler
"""

import json
import os
import re
import uuid
from pathlib import Path
from typing import Any

import pandas as pd

from app.core.errors import NotFoundError

_ID_RE = re.compile(r"^ds_[0-9a-f]{12}$")
_RUN_RE = re.compile(r"^run_[0-9a-f]{12}$")
_CRUN_RE = re.compile(r"^crun_[0-9a-f]{12}$")
_IV_RE = re.compile(r"^(scn|sim)_[0-9a-f]{12}$")
TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%S"


class DatasetStorage:
    def __init__(self, root: Path | str) -> None:
        self.root = Path(root)
        for sub in ("raw", "processed", "metadata", "anomalies", "causal", "interventions"):
            (self.root / sub).mkdir(parents=True, exist_ok=True)

    @staticmethod
    def new_id() -> str:
        return f"ds_{uuid.uuid4().hex[:12]}"

    @staticmethod
    def check_id(dataset_id: str) -> str:
        """Reject anything that is not one of our ids (prevents path traversal)."""
        if not _ID_RE.match(dataset_id):
            raise NotFoundError(f"Dataset '{dataset_id}' was not found.")
        return dataset_id

    def path(self, kind: str, dataset_id: str) -> Path:
        self.check_id(dataset_id)
        mapping = {
            "metrics": ("raw", f"{dataset_id}_metrics.csv"),
            "events": ("raw", f"{dataset_id}_events.csv"),
            "labels": ("raw", f"{dataset_id}_labels.csv"),
            "processed": ("processed", f"{dataset_id}_processed.csv"),
            "metadata": ("metadata", f"{dataset_id}.json"),
        }
        folder, name = mapping[kind]
        return self.root / folder / name

    def write_csv(self, kind: str, dataset_id: str, df: pd.DataFrame,
                  float_format: str | None = None) -> Path:
        target = self.path(kind, dataset_id)
        tmp = target.with_suffix(target.suffix + ".tmp")
        df.to_csv(tmp, index=False, date_format=TIMESTAMP_FORMAT, float_format=float_format)
        os.replace(tmp, target)
        return target

    def read_csv(self, kind: str, dataset_id: str, **kwargs: Any) -> pd.DataFrame:
        target = self.path(kind, dataset_id)
        if not target.exists():
            raise NotFoundError(f"No {kind} file for dataset '{dataset_id}'.")
        return pd.read_csv(target, **kwargs)

    def exists(self, kind: str, dataset_id: str) -> bool:
        return self.path(kind, dataset_id).exists()

    def write_json(self, dataset_id: str, data: dict[str, Any]) -> Path:
        target = self.path("metadata", dataset_id)
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        os.replace(tmp, target)
        return target

    def read_json(self, dataset_id: str) -> dict[str, Any]:
        target = self.path("metadata", dataset_id)
        if not target.exists():
            raise NotFoundError(f"Dataset '{dataset_id}' was not found.")
        return json.loads(target.read_text(encoding="utf-8"))

    def delete(self, dataset_id: str) -> None:
        for kind in ("metrics", "events", "labels", "processed", "metadata"):
            self.path(kind, dataset_id).unlink(missing_ok=True)

    # ---------------------------------------------------------- anomaly runs
    @staticmethod
    def new_run_id() -> str:
        return f"run_{uuid.uuid4().hex[:12]}"

    def run_path(self, run_id: str) -> Path:
        if not _RUN_RE.match(run_id):  # also blocks path traversal
            raise NotFoundError(f"Anomaly run '{run_id}' was not found.")
        return self.root / "anomalies" / f"{run_id}.json"

    def write_run(self, run_id: str, data: dict[str, Any]) -> Path:
        target = self.run_path(run_id)
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, default=str), encoding="utf-8")
        os.replace(tmp, target)
        return target

    def read_run(self, run_id: str) -> dict[str, Any]:
        target = self.run_path(run_id)
        if not target.exists():
            raise NotFoundError(f"Anomaly run '{run_id}' was not found.")
        return json.loads(target.read_text(encoding="utf-8"))

    def delete_run(self, run_id: str) -> None:
        self.run_path(run_id).unlink(missing_ok=True)

    # ----------------------------------------------------------- causal runs
    @staticmethod
    def new_causal_run_id() -> str:
        return f"crun_{uuid.uuid4().hex[:12]}"

    def causal_path(self, run_id: str) -> Path:
        if not _CRUN_RE.match(run_id):  # also blocks path traversal
            raise NotFoundError(f"Causal run '{run_id}' was not found.")
        return self.root / "causal" / f"{run_id}.json"

    def write_causal(self, run_id: str, data: dict[str, Any]) -> Path:
        target = self.causal_path(run_id)
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, default=str), encoding="utf-8")
        os.replace(tmp, target)
        return target

    def read_causal(self, run_id: str) -> dict[str, Any]:
        target = self.causal_path(run_id)
        if not target.exists():
            raise NotFoundError(f"Causal run '{run_id}' was not found.")
        return json.loads(target.read_text(encoding="utf-8"))

    def delete_causal(self, run_id: str) -> None:
        self.causal_path(run_id).unlink(missing_ok=True)

    # ----------------------------------------------------------- interventions (scenarios and simulations)
    @staticmethod
    def new_intervention_id(prefix: str) -> str:
        if prefix not in ("scn", "sim"):
            raise ValueError("prefix must be 'scn' or 'sim'")
        return f"{prefix}_{uuid.uuid4().hex[:12]}"

    def intervention_path(self, item_id: str) -> Path:
        if not _IV_RE.match(item_id):  # also blocks path traversal
            raise NotFoundError(f"Item '{item_id}' was not found.")
        return self.root / "interventions" / f"{item_id}.json"

    def write_intervention(self, item_id: str, data: dict[str, Any]) -> Path:
        target = self.intervention_path(item_id)
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, default=str), encoding="utf-8")
        os.replace(tmp, target)
        return target

    def read_intervention(self, item_id: str) -> dict[str, Any]:
        target = self.intervention_path(item_id)
        if not target.exists():
            raise NotFoundError(f"Item '{item_id}' was not found.")
        return json.loads(target.read_text(encoding="utf-8"))

    def delete_intervention(self, item_id: str) -> None:
        self.intervention_path(item_id).unlink(missing_ok=True)
