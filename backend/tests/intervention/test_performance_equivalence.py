"""Phase 8: the speed-ups must not change a single number. Each fast path is checked against the original computation."""

import numpy as np

from app.intervention.interventions import InterventionSpec
from app.intervention.model import Imposed
from app.intervention.optimizer import _optimize, optimize
from app.intervention.risk import z_series
from tests.intervention.conftest import CR, fast_config


def _reference_extrapolation(model, state, imposed, horizon):
    """The original per-step implementation of the extrapolation ratio (kept here as the reference)."""
    traj = model.simulate(state, imposed, horizon, ensemble=True)
    X = np.concatenate([np.repeat(state.history[None], traj.values.shape[0], axis=0), traj.values], axis=1)
    L, K = len(state.history), traj.values.shape[0]
    col = {n: i for i, n in enumerate(model.names)}
    do = {i.variable: i for i in imposed}
    out = {}
    for v, eq in model.equations.items():
        dmax = np.zeros(K)
        for step in range(horizon):
            if v in do and step >= do[v].start:
                continue
            t = L + step
            row = np.column_stack([X[:, t - 1, col[v]]] + [X[:, t - lag, col[pn]] for pn, lag in eq.parents])
            dmax = np.maximum(dmax, eq.design_distance(row))
        out[v] = float(dmax.max() / max(eq.d99, 1e-9))
    return out, traj.extrapolation


def test_vectorised_extrapolation_equals_the_per_step_reference(engine):
    m, st = engine.model, engine.state
    for imposed in ([], [Imposed("coolant_flow_lpm", engine.current["coolant_flow_lpm"], 40.0, 0, 0)],
                    [Imposed("coolant_flow_lpm", engine.current["coolant_flow_lpm"], 40.0, 20, 10)]):
        ref, fast = _reference_extrapolation(m, st, imposed, 60)
        assert ref.keys() == fast.keys()
        assert all(abs(ref[k] - fast[k]) <= 1e-12 * max(1.0, abs(ref[k])) for k in ref)


def test_cached_frozen_z_equals_the_original_series_for_every_member(engine):
    r = engine.resolve([InterventionSpec(variable="coolant_flow_lpm", value=40.0)], effects=False)
    ev = engine.evaluate(r, ensemble=True)
    freeze = dict(freeze_context=True, hold=engine.state.exogenous)

    def slow(values):
        return z_series(engine.context, engine.history, values, engine.names, engine.state.step_seconds, engine.targets, **freeze) * engine.sign

    assert np.array_equal(ev.zc, slow(ev.central))
    assert np.array_equal(ev.ze, np.stack([slow(ev.ens[k]) for k in range(ev.ens.shape[0])]))


def test_optimization_is_memoised_per_engine_and_equals_a_fresh_search(engine):
    a = optimize(engine)
    assert optimize(engine) is a
    fresh = _optimize(engine)
    assert fresh.model_dump(mode="json") == a.model_dump(mode="json")


def test_repeated_optimization_requests_return_identical_results(ivclient, env):
    body = {"incident_id": "incident_1", "config": fast_config().model_dump(mode="json")}
    a = ivclient.post(f"{CR}/{env.run_id}/optimizations", json=body).json()
    b = ivclient.post(f"{CR}/{env.run_id}/optimizations", json=body).json()
    assert a["simulation_id"] != b["simulation_id"]  # each request is still recorded
    assert a["result"] == b["result"] and a["explanation"] == b["explanation"]


def test_follow_context_mode_still_works(env):
    cfg = fast_config()
    cfg.target.context = "follow"
    eng = env.iv.engine(env.run_id, cfg, "incident_1")
    r = eng.resolve([InterventionSpec(variable="coolant_flow_lpm", value=40.0)], effects=False)
    ev = eng.evaluate(r, ensemble=True)
    assert ev.ze.shape[0] == ev.ens.shape[0] and np.isfinite(ev.ze).all()
