"""Performance benchmark: wall time per pipeline stage, API latency/throughput and memory.

    python -m app.perf.benchmark --seed 42 --n-steps 10000 --out ../evaluation/performance_report.md

Every number in the report is measured by this script on the machine that runs it (the report records the machine).
Synthetic data only. Nothing is estimated.
"""

import argparse
import json
import os
import platform
import statistics
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from app.anomaly.config import AnomalyConfig
from app.anomaly.engine import AnomalyEngine
from app.api import deps
from app.causal.baseline import baseline_mask
from app.causal.config import CausalConfig
from app.causal.discovery import discover
from app.causal.rootcause import rank_root_causes
from app.data.generators.config import GeneratorConfig
from app.data.generators.industrial import LABEL_COLUMNS, generate
from app.data.ingestion.pipeline import run_pipeline
from app.data.storage.files import DatasetStorage
from app.database.session import make_engine, make_session_factory
from app.intervention.config import FullConfig
from app.intervention.engine import InterventionEngine
from app.intervention.optimizer import optimize
from app.main import app
from app.reliability.sensors import diagnose
from app.services.anomaly_service import AnomalyService
from app.services.causal_service import CausalService
from app.services.dataset_service import DatasetService
from app.services.intervention_service import InterventionService
from app.services.dashboard_service import DashboardService
from app.services.reliability_service import ReliabilityService

API = "/api/v1"


def rss_mb() -> float | None:
    """Current resident set size in MB (Linux /proc, else None)."""
    try:
        with open("/proc/self/status") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) / 1024
    except OSError:
        return None
    return None


def peak_rss_mb() -> float | None:
    try:
        import resource
        v = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return v / 1024 if sys.platform != "darwin" else v / 1024 / 1024
    except ImportError:  # Windows
        return None


TRACE = False  # pass 1 measures time (no tracemalloc: it slows allocation-heavy code several-fold); pass 2 measures memory


class Stage:
    def __init__(self, rows: list[dict], name: str) -> None:
        self.rows, self.name = rows, name

    def __enter__(self) -> "Stage":
        if TRACE:
            tracemalloc.start()
        self.t = time.perf_counter()
        return self

    def __exit__(self, *exc) -> None:
        dt = time.perf_counter() - self.t
        peak = None
        if TRACE:
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
        self.rows.append({"stage": self.name, "seconds": round(dt, 3),
                          "python_peak_alloc_mb": None if peak is None else round(peak / 1e6, 1),
                          "rss_mb_after": None if rss_mb() is None else round(rss_mb(), 0)})


def stages(seed: int, n_steps: int) -> tuple[list[dict], dict]:
    global TRACE
    TRACE = False
    rows, info = _stages(seed, n_steps)
    TRACE = True
    mem, _ = _stages(seed, n_steps)
    TRACE = False
    for r, m in zip(rows, mem):
        r["python_peak_alloc_mb"] = m["python_peak_alloc_mb"]
    return rows, info


def _stages(seed: int, n_steps: int) -> tuple[list[dict], dict]:
    rows: list[dict] = []
    with Stage(rows, "data generation + processing (validate, clean, features)"):
        data = generate(GeneratorConfig(seed=seed, n_steps=n_steps))
        clean = run_pipeline(data.metrics_raw, data.events, labels=data.labels, label_columns=LABEL_COLUMNS).clean
    with Stage(rows, "anomaly detection: fit baseline"):
        eng = AnomalyEngine(AnomalyConfig(seed=seed))
        eng.fit(clean)
    with Stage(rows, "anomaly detection: detect (3 methods)"):
        run = eng.run(clean, None)
    guard = np.asarray(run.guard)
    ccfg = CausalConfig(n_bootstrap=20)
    index = pd.DatetimeIndex(clean.index)
    mask = baseline_mask(index, run.report.anomalies, guard, ccfg.baseline_pad_steps)
    with Stage(rows, "causal discovery (20 bootstrap resamples)"):
        graph = discover(clean, mask, ccfg)
    with Stage(rows, "root-cause ranking"):
        roots = rank_root_causes(clean, graph, run.report.anomalies, mask, ccfg)
    inc = next(i for i in roots.incidents if i.kind == "failure")
    cfg = FullConfig()
    with Stage(rows, "structural model fit + anchor (30-member bootstrap)"):
        ie = InterventionEngine.build(clean, graph, roots.incidents, eng.context, eng.context.out_of_context(clean).to_numpy(), cfg, inc.id)
    with Stage(rows, "simulation: baseline (point + 30-member ensemble)"):
        ie.baseline()
    spec = None
    with Stage(rows, "simulation: one what-if (point + ensemble)"):
        from app.intervention.interventions import InterventionSpec
        spec = InterventionSpec(variable="coolant_flow_lpm", value=min(ie.current["coolant_flow_lpm"] + 10, 60))
        ie.evaluate(ie.resolve([spec], effects=False), ensemble=True)
    with Stage(rows, "optimization (full search)"):
        res = optimize(ie)
    with Stage(rows, "sensor diagnostics"):
        diagnose(clean, eng.context, graph, guard=guard)
    info = {"n_rows": len(clean), "incident": inc.id, "optimizer_status": res.status, "n_evaluations": res.n_evaluated}
    return rows, info


def latency(fn, n: int) -> dict:
    ts = []
    for _ in range(n):
        t = time.perf_counter()
        r = fn()
        ts.append(time.perf_counter() - t)
        assert r.status_code < 400, r.text[:200]
    ts.sort()
    p95 = ts[min(len(ts) - 1, int(np.ceil(0.95 * len(ts))) - 1)]
    return {"n": n, "mean_ms": round(1000 * statistics.mean(ts), 1), "p95_ms": round(1000 * p95, 1), "max_ms": round(1000 * ts[-1], 1),
            "throughput_rps": round(n / sum(ts), 1)}


def api_bench(seed: int, n_steps: int, n_get: int) -> list[dict]:
    root = Path(tempfile.mkdtemp())
    sess = make_session_factory(make_engine("sqlite://"))
    ds = DatasetService(DatasetStorage(root), sess)
    an = AnomalyService(ds)
    ca = CausalService(an)
    iv = InterventionService(ca)
    rs = ReliabilityService(iv)
    app.dependency_overrides.update({deps.get_dataset_service: lambda: ds, deps.get_anomaly_service: lambda: an,
                                    deps.get_causal_service: lambda: ca, deps.get_intervention_service: lambda: iv,
                                    deps.get_reliability_service: lambda: rs, deps.get_dashboard_service: lambda: DashboardService(rs)})
    out: list[dict] = []
    try:
        c = TestClient(app)
        t = time.perf_counter()
        r = c.post(f"{API}/datasets/generate", json={"seed": seed, "n_steps": n_steps})
        d = r.json()["id"]
        out.append({"endpoint": "POST /datasets/generate", "cold_s": round(time.perf_counter() - t, 2)})
        t = time.perf_counter()
        c.post(f"{API}/datasets/{d}/anomaly-runs", json={})
        out.append({"endpoint": "POST /datasets/{id}/anomaly-runs", "cold_s": round(time.perf_counter() - t, 2)})
        t = time.perf_counter()
        run = c.post(f"{API}/datasets/{d}/causal-runs", json={"evaluate": False}).json()["run_id"]
        out.append({"endpoint": "POST /datasets/{id}/causal-runs", "cold_s": round(time.perf_counter() - t, 2)})
        inc = next(i["id"] for i in c.get(f"{API}/causal-runs/{run}/root-causes").json()["items"] if i["kind"] == "failure")
        body = {"incident_id": inc}
        t = time.perf_counter()
        c.post(f"{API}/causal-runs/{run}/optimizations", json=body)
        out.append({"endpoint": "POST /causal-runs/{id}/optimizations (first call: engine build + search; repeats served from the engine cache)", "cold_s": round(time.perf_counter() - t, 2)})
        out[-1].update(latency(lambda: c.post(f"{API}/causal-runs/{run}/optimizations", json=body), 3))
        out.append({"endpoint": "POST /causal-runs/{id}/comparisons", **latency(
            lambda: c.post(f"{API}/causal-runs/{run}/comparisons",
                           json={"incident_id": inc, "scenarios": [{"name": "A", "interventions": [{"variable": "coolant_flow_lpm", "value": 40}]}]}), 3)})
        t = time.perf_counter()
        c.post(f"{API}/causal-runs/{run}/reliability/recommendation", json=body)
        out.append({"endpoint": "POST /causal-runs/{id}/reliability/recommendation (first call, after the optimization above)", "cold_s": round(time.perf_counter() - t, 2)})
        out[-1].update(latency(lambda: c.post(f"{API}/causal-runs/{run}/reliability/recommendation", json=body), 3))
        for name, fn in [("GET /causal-runs/{id}/reliability", lambda: c.get(f"{API}/causal-runs/{run}/reliability")),
                         ("GET /causal-runs/{id}/sensor-diagnostics", lambda: c.get(f"{API}/causal-runs/{run}/sensor-diagnostics")),
                         ("GET /causal-runs/{id}/dashboard (optimization memoised)", lambda: c.get(f"{API}/causal-runs/{run}/dashboard", params={"incident_id": inc, "include_optimization": "true"})),
                         ("GET /causal-runs/{id}/graph", lambda: c.get(f"{API}/causal-runs/{run}/graph")),
                         ("GET /causal-runs/{id}/root-causes", lambda: c.get(f"{API}/causal-runs/{run}/root-causes")),
                         ("GET /causal-runs/{id}/simulations (DB query)", lambda: c.get(f"{API}/causal-runs/{run}/simulations")),
                         ("GET /datasets (DB query)", lambda: c.get(f"{API}/datasets")),
                         ("GET /health", lambda: c.get(f"{API}/health"))]:
            out.append({"endpoint": name, **latency(fn, n_get)})
        failures = 0
        for ep in ("/health", f"/causal-runs/{run}/graph", f"/causal-runs/{run}/reliability"):
            for _ in range(10):
                failures += int(c.get(API + ep).status_code >= 400)
        out.append({"endpoint": "API failure rate over 30 GETs", "failures": failures, "n": 30})
    finally:
        app.dependency_overrides.clear()
    return out


def to_markdown(seed: int, n_steps: int, rows: list[dict], info: dict, api: list[dict], note: str) -> str:
    L = ["# Performance report", "", note, "",
         "## Environment", "", f"- Python {platform.python_version()} on {platform.platform()}, {os.cpu_count()} CPU(s)",
         f"- numpy {np.__version__}, pandas {pd.__version__}",
         f"- Dataset: synthetic, seed {seed}, {info['n_rows']} rows; incident benchmarked: {info['incident']}; optimizer status "
         f"`{info['optimizer_status']}` after {info['n_evaluations']} simulations",
         f"- Process peak RSS at the end: {peak_rss_mb() and round(peak_rss_mb())} MB (Linux `ru_maxrss`; None on Windows)", "",
         "## Stage timings (single run, wall clock)", "",
         "| Stage | Seconds (no tracing) | Peak Python allocation (MB, separate traced pass) | RSS after (MB) |", "|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['stage']} | {r['seconds']} | {r['python_peak_alloc_mb']} | {r['rss_mb_after']} |")
    L += ["", "Timings and memory come from two separate passes of the same code, because tracemalloc slows allocation-heavy stages several-fold.", "",
          "## API latency and throughput (in-process TestClient, no network)", "",
          "| Endpoint | Cold (s) | n | Mean (ms) | P95 (ms) | Max (ms) | Throughput (req/s) |", "|---|---|---|---|---|---|---|"]
    for a in api:
        if "failures" in a:
            L.append(f"| {a['endpoint']} | | {a['n']} | | | | failures: {a['failures']} |")
        else:
            L.append(f"| {a['endpoint']} | {a.get('cold_s', '')} | {a.get('n', '')} | {a.get('mean_ms', '')} | {a.get('p95_ms', '')} | "
                     f"{a.get('max_ms', '')} | {a.get('throughput_rps', '')} |")
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--n-steps", type=int, default=10000)
    ap.add_argument("--get-repeats", type=int, default=30)
    ap.add_argument("--out", type=Path, default=Path("../evaluation/performance_report.md"))
    ap.add_argument("--note", default="Measured by `python -m app.perf.benchmark` on synthetic data.")
    args = ap.parse_args(argv)
    rows, info = stages(args.seed, args.n_steps)
    api = api_bench(args.seed, args.n_steps, args.get_repeats)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    md = to_markdown(args.seed, args.n_steps, rows, info, api, args.note)
    args.out.write_text(md)
    args.out.with_suffix(".json").write_text(json.dumps({"stages": rows, "api": api, "info": info}, indent=2))
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
