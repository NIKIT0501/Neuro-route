"""The ground truth and the labels must never reach inference."""

import inspect
import re
from pathlib import Path

import numpy as np
import pytest

from app.causal import baseline, baselines, discovery, rootcause, viz
from app.causal.discovery import discover
from app.causal.rootcause import rank_root_causes
from app.core.errors import NotFoundError

from .conftest import cfg

INFERENCE_MODULES = [discovery, rootcause, viz, baseline, baselines]
FORBIDDEN = re.compile(r"ground_truth|is_abnormal|app\.data\.generators|\blabels\b|label_columns|causal\.evaluation|scm\b|EQUATIONS")


@pytest.mark.parametrize("module", INFERENCE_MODULES, ids=lambda m: m.__name__)
def test_inference_modules_never_reference_truth_or_labels(module):
    code = "\n".join(line for line in Path(inspect.getsourcefile(module)).read_text().splitlines()
                     if not line.lstrip().startswith("#"))
    code = re.sub(r'""".*?"""', "", code, flags=re.S)  # docstrings may explain the rule
    assert not FORBIDDEN.search(code), f"{module.__name__} references forbidden names"


def test_inference_functions_have_no_truth_or_label_parameters():
    for fn in (discover, rank_root_causes):
        params = set(inspect.signature(fn).parameters)
        assert not params & {"labels", "ground_truth", "truth", "episodes", "is_abnormal"}


def test_evaluation_is_the_only_module_that_reads_the_ground_truth():
    from app.causal import evaluation
    assert "ground_truth" in inspect.getsource(evaluation)
    for module in INFERENCE_MODULES:
        assert "evaluation" not in {n.split(".")[-1] for n in module.__dict__ if inspect.ismodule(module.__dict__[n])}


def test_graph_and_ranking_do_not_depend_on_future_rows_outside_the_baseline(scm_fault):
    mask = np.ones(len(scm_fault), dtype=bool)
    mask[2850:] = False
    future_changed = scm_fault.copy()
    future_changed.iloc[3500:] = 0.0
    assert discover(scm_fault, mask, cfg()).model_dump() == discover(future_changed, mask, cfg()).model_dump()


def test_service_run_does_not_need_the_ground_truth(cclient, causal_service, monkeypatch):
    ds = cclient.post("/api/v1/datasets/generate", json={"seed": 5, "n_steps": 5000}).json()["id"]
    reference = cclient.post(f"/api/v1/datasets/{ds}/causal-runs", json={"evaluate": False}).json()

    def refuse(_dataset_id):
        raise NotFoundError("no ground truth")

    monkeypatch.setattr(causal_service.datasets, "ground_truth", refuse)
    again = cclient.post(f"/api/v1/datasets/{ds}/causal-runs", json={"evaluate": True})
    assert again.status_code == 201 and again.json()["has_evaluation"] is False  # skipped, not failed
    g1 = cclient.get(f"/api/v1/causal-runs/{reference['run_id']}/edges", params={"limit": 500}).json()["items"]
    g2 = cclient.get(f"/api/v1/causal-runs/{again.json()['run_id']}/edges", params={"limit": 500}).json()["items"]
    assert g1 == g2


def test_labels_are_not_read_for_inference(cclient, causal_service, monkeypatch):
    ds = cclient.post("/api/v1/datasets/generate", json={"seed": 6, "n_steps": 5000}).json()["id"]
    first = cclient.post(f"/api/v1/datasets/{ds}/causal-runs", json={"evaluate": False}).json()
    storage = causal_service.storage
    original = storage.exists

    monkeypatch.setattr(storage, "exists", lambda kind, i: False if kind == "labels" else original(kind, i))
    second = cclient.post(f"/api/v1/datasets/{ds}/causal-runs", json={"evaluate": False}).json()
    e1 = cclient.get(f"/api/v1/causal-runs/{first['run_id']}/edges").json()["items"]
    e2 = cclient.get(f"/api/v1/causal-runs/{second['run_id']}/edges").json()["items"]
    assert e1 == e2
