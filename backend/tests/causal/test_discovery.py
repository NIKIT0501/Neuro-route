import numpy as np
import pandas as pd
import pytest

from app.causal.baselines import correlation_baseline, granger_baseline
from app.causal.config import CausalConfig
from app.causal.discovery import DiscoveryError, discover, fisher_p

from .conftest import cfg, make_scm

ALL = lambda df: np.ones(len(df), dtype=bool)


def edges(g):
    return {(e.source, e.target): e for e in g.edges}


@pytest.fixture(scope="module")
def graph(scm):
    return discover(scm, ALL(scm), cfg())


def test_recovers_true_edges_with_direction_and_lag(graph):
    e = edges(graph)
    assert ("u", "x") in e and e[("u", "x")].lag == 1 and e[("u", "x")].direction == "directed"
    assert ("x", "y") in e and e[("x", "y")].lag == 2
    assert ("w", "a") in e and ("w", "b") in e
    assert e[("x", "y")].sign == "+" and e[("x", "y")].status == "supported"


def test_no_reverse_edges_time_order_gives_direction(graph):
    e = edges(graph)
    assert ("y", "x") not in e and ("x", "u") not in e and ("a", "w") not in e


def test_confounder_does_not_create_edge_between_siblings(scm, graph):
    """a and b correlate only via w: the naive baseline links them, conditioning removes the link."""
    assert abs(np.corrcoef(scm["a"], scm["b"])[0, 1]) > 0.5
    naive = {frozenset((e["source"], e["target"])) for e in correlation_baseline(scm, ALL(scm), 0.5)}
    assert frozenset(("a", "b")) in naive
    found = {frozenset((e.source, e.target)) for e in graph.edges}
    assert frozenset(("a", "b")) not in found


def test_chain_shortcut_is_not_added(graph):
    """u -> x -> y must not be reported as a direct u -> y edge."""
    assert ("u", "y") not in edges(graph)


def test_pairwise_granger_overconnects_the_chain(scm):
    pairs = {(e["source"], e["target"]) for e in granger_baseline(scm, ALL(scm), cfg())}
    assert ("u", "y") in pairs  # indirect effect looks direct without conditioning


def test_independent_variable_has_no_edges(graph):
    assert all("c" not in (e.source, e.target) for e in graph.edges)


def test_exogenous_have_no_incoming_edges(graph):
    assert all(e.target not in ("u", "w") for e in graph.edges)
    assert {n.id: n.exogenous for n in graph.nodes}["u"] is True


def test_forbidden_edges_are_excluded(scm):
    g = discover(scm, ALL(scm), cfg(forbidden_edges=[("x", "y")]))
    assert ("x", "y") not in edges(g)


def test_edge_schema_is_complete(graph):
    e = edges(graph)[("x", "y")]
    for field in ("source", "target", "direction", "strength", "confidence", "lag", "method", "evidence", "status",
                  "partial_correlation", "p_value", "causal_claim"):
        assert getattr(e, field) not in (None, "")
    assert 0 <= e.confidence <= 1 and 0 < e.strength <= 1 and e.method == "pcmci_lite"
    assert any("temporal precedence" in s for s in e.evidence) and "Hypothesis" in e.causal_claim


def test_nothing_is_called_supported_without_resampling(scm):
    g = discover(scm, ALL(scm), cfg(n_bootstrap=0))
    assert g.edges and all(e.status == "tentative" and e.confidence == 0.0 for e in g.edges)
    assert any("no stability evidence" in s.lower() for s in g.edges[0].evidence)


def test_contemporaneous_link_is_undirected_and_tentative():
    df = make_scm(contemporaneous=True)
    g = discover(df, ALL(df), cfg(max_lag=2))
    same_time = [e for e in g.edges if e.contemporaneous and {e.source, e.target} == {"x", "y"}]
    assert same_time and same_time[0].direction == "undirected" and same_time[0].lag == 0
    assert same_time[0].status == "tentative" and "undirected" in " ".join(same_time[0].evidence)


def test_lagged_only_mode_reports_no_lag_zero_edges():
    df = make_scm(contemporaneous=True)
    g = discover(df, ALL(df), cfg(include_contemporaneous=False))
    assert all(not e.contemporaneous for e in g.edges)


def test_shuffled_rows_destroy_lagged_edges(scm):
    rng = np.random.default_rng(1)
    shuffled = scm.iloc[rng.permutation(len(scm))].reset_index(drop=True)
    shuffled.index = scm.index
    g = discover(shuffled, ALL(shuffled), cfg(include_contemporaneous=False))
    assert ("x", "y") not in edges(g) and len(g.edges) <= 2


def test_values_outside_the_baseline_cannot_influence_discovery(scm):
    mask = np.zeros(len(scm), dtype=bool)
    mask[:2500] = True
    altered = scm.copy()
    altered.iloc[2500:] = np.random.default_rng(5).normal(size=(len(scm) - 2500, scm.shape[1])) * 100
    g1, g2 = discover(scm, mask, cfg()), discover(altered, mask, cfg())
    assert g1.model_dump() == g2.model_dump()


def test_reproducible_for_same_seed_and_bootstrap_depends_on_seed(scm):
    a, b = discover(scm, ALL(scm), cfg(seed=3)), discover(scm, ALL(scm), cfg(seed=3))
    assert a.model_dump() == b.model_dump()
    assert {e.id for e in discover(scm, ALL(scm), cfg(seed=4)).edges} >= {"x->y", "u->x"}


def test_survives_missing_values(scm):
    df = scm.copy()
    rng = np.random.default_rng(2)
    for col in ("x", "y", "u"):
        df.loc[df.sample(frac=0.03, random_state=int(rng.integers(1000))).index, col] = np.nan
    g = discover(df, ALL(df), cfg())
    assert ("x", "y") in edges(g)
    assert g.n_baseline_rows < len(df) - 6


def test_all_missing_column_is_an_error(scm):
    df = scm.copy()
    df["c"] = np.nan
    with pytest.raises(DiscoveryError, match="clean baseline rows"):
        discover(df, ALL(df), cfg())


def test_invalid_inputs(scm):
    with pytest.raises(DiscoveryError, match="Unknown variables"):
        discover(scm, ALL(scm), cfg(variables=["x", "y", "nope"]))
    with pytest.raises(DiscoveryError, match="Baseline mask"):
        discover(scm, np.ones(10, dtype=bool), cfg())
    with pytest.raises(DiscoveryError, match="clean baseline rows"):
        discover(scm.iloc[:150], ALL(scm.iloc[:150]), cfg(min_baseline_rows=400))
    const = scm.assign(c=1.0)
    with pytest.raises(DiscoveryError, match="zero-variance"):
        discover(const, ALL(const), cfg())
    with pytest.raises(DiscoveryError, match="forbidden_edges"):
        discover(scm, ALL(scm), cfg(forbidden_edges=[("x", "zzz")]))


def test_config_validation():
    with pytest.raises(ValueError):
        CausalConfig(tentative_confidence=0.9, supported_confidence=0.5)
    with pytest.raises(ValueError):
        CausalConfig(variables=["a", "b"])
    with pytest.raises(ValueError):
        CausalConfig(max_lag=0)
    with pytest.raises(ValueError):
        CausalConfig(min_incident_severity="SEVERE")
    assert CausalConfig(min_incident_severity="high").min_incident_severity == "HIGH"


def test_fisher_p_behaves():
    assert fisher_p(0.0, 1000, 0) == pytest.approx(1.0)
    assert fisher_p(0.3, 1000, 0) < 1e-10
    assert fisher_p(0.3, 4, 3) == 1.0  # not enough degrees of freedom


def test_unobserved_confounder_is_a_documented_limit():
    """Hidden common cause h drives p and q. Causal sufficiency is violated, so the engine CANNOT avoid linking them.

    It finds an undirected same-time link and also a spurious lagged q -> p edge (h is autocorrelated, so q's past
    predicts p). This is the known limit of observational discovery; every edge therefore carries the assumption text.
    """
    rng = np.random.default_rng(9)
    n = 4000
    h = np.zeros(n)
    for t in range(1, n):
        h[t] = 0.9 * h[t - 1] + rng.normal()
    p, q = h + 0.3 * rng.normal(size=n), h + 0.3 * rng.normal(size=n)
    df = pd.DataFrame({"p": p, "q": q, "r": rng.normal(size=n)}, index=pd.date_range("2026-01-01", periods=n, freq="min"))
    g = discover(df, ALL(df), CausalConfig(exogenous=[], n_bootstrap=10, min_baseline_rows=200))
    linked = [e for e in g.edges if {e.source, e.target} == {"p", "q"}]
    assert linked, "the hidden-confounder artefact is expected to appear"
    same_time = [e for e in linked if e.contemporaneous]
    assert same_time and same_time[0].direction == "undirected" and same_time[0].status == "tentative"
    assert all("no hidden confounders" in e.causal_claim for e in linked)
    assert any("no important unobserved common causes" in a for a in g.assumptions)
    assert all(e.target != "r" and e.source != "r" for e in g.edges)
