"""Causal graph representation (learned structure only; domain knowledge and ground truth live elsewhere)."""

from typing import Any

from pydantic import BaseModel, Field

CAUSAL_CLAIM = ("Hypothesis under the stated assumptions (no hidden confounders, approximate linearity, "
                "stable mechanisms); not a proven causal effect.")


class LagEvidence(BaseModel):
    lag: int
    partial_correlation: float
    p_value: float


class CausalEdge(BaseModel):
    id: str
    source: str
    target: str
    direction: str = Field("directed", description="'directed' (cause precedes effect) or 'undirected' (lag 0, unresolved).")
    lag: int = Field(description="Dominant lag in sampling steps (0 = contemporaneous).")
    contemporaneous: bool
    sign: str = Field(description="'+' or '-' (sign of the partial correlation).")
    strength: float = Field(description="|partial correlation| at the dominant lag, given the other parents.")
    partial_correlation: float
    p_value: float
    confidence: float = Field(description="Block-bootstrap frequency of the edge (0-1). 0 if bootstrap was disabled.")
    lag_confidence: float = Field(description="Bootstrap frequency of the same dominant lag, among resamples with the edge.")
    status: str = Field(description="'supported' | 'tentative'. Neither means proven; see causal_claim.")
    method: str = "pcmci_lite"
    other_lags: list[LagEvidence] = []
    evidence: list[str]
    causal_claim: str = CAUSAL_CLAIM


class CausalNode(BaseModel):
    id: str
    label: str
    unit: str = ""
    role: str = ""
    component: str = ""
    exogenous: bool = False
    autocorrelation: float | None = None
    n_parents: int = 0
    n_children: int = 0


class CausalGraph(BaseModel):
    method: str
    nodes: list[CausalNode]
    edges: list[CausalEdge]
    n_baseline_rows: int
    parameters: dict[str, Any]
    assumptions: list[str]
    warnings: list[str] = []


ASSUMPTIONS = [
    "Causal sufficiency: no important unobserved common causes of the observed sensors.",
    "Causal Markov and faithfulness hold approximately (no exact cancellation of effects).",
    "Mechanisms are stable and approximately linear during the clean baseline period.",
    "The lag window covers the true delays and the sampling rate resolves them.",
    "Sensor noise is independent across sensors; noisy sensors blur lag estimates and may add weak links.",
    "Plant inputs (exogenous list) are not caused by the sensors. This is domain knowledge, not learned.",
]
