"""Sensor / data-quality diagnostics: can a deviation be trusted as a *physical* change?

Detected per variable (all causal, observed data only):
  frozen / disconnected   exactly equal consecutive readings in a variable that normally never repeats exactly
                          (a forward-filled gap looks the same, so the kind is reported as ``frozen_or_filled``)
  spike                   isolated reading that jumps away and comes straight back
  level_shift / drift     sustained deviation from the operating-context expectation (fast vs gradual onset)
  missing                 share of missing values reported by ingestion (``raw_missing``)

A level shift or drift can be a real physical change OR a biased/drifting sensor. The only evidence available
without a second sensor is **propagation**: a physical change in v must reach the variables that v causes in the
discovered graph; a measurement fault stays in v. ``propagation`` records that check. For a variable with no
(reliable) children the question cannot be answered from this data, and the verdict says so (``ambiguous_leaf``).
This reduces, but does not remove, the confusion between sensor faults and physical faults.
"""

from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

from app.anomaly.context import ContextModel, robust_scale
from app.causal.graph import CausalGraph
from app.data.variables import VARIABLE_BY_NAME

Kind = Literal["frozen_or_filled", "spike", "level_shift", "drift", "missing"]
Verdict = Literal["corroborated_physical", "inconsistent_with_physical", "ambiguous_leaf", "weakly_corroborated", "not_testable"]


class SensorConfig(BaseModel):
    frozen_min_steps: int = Field(8, ge=3, description="Equal consecutive readings that count as frozen.")
    natural_repeat_limit: float = Field(0.2, description="Variables repeating exactly more often than this in the training "
                                        "window are piecewise constant by nature and are not tested for freezing.")
    train_fraction: float = Field(0.1, description="Leading share of rows used as the 'normal' reference.")
    spike_sigma: float = Field(10.0, description="Jump size in robust sigmas of the first difference.")
    shift_window: int = Field(30, ge=5)
    shift_z: float = Field(3.0, description="Rolling mean residual z that opens a shift episode.")
    min_episode_steps: int = Field(40, ge=5)
    fast_onset_steps: int = Field(20, description="Onset (20%->80% of the final level) faster than this is a level shift.")
    child_min_confidence: float = Field(0.4, description="Only edges at least this stable are used as propagation evidence.")
    child_response_z: float = Field(1.5, description="A child 'responds' if its mean z moves this far in the expected direction.")
    missing_warn_fraction: float = Field(0.02, description="Missing share above which a variable is flagged.")
    gap_min_steps: int = Field(8, ge=2, description="Consecutive NaN steps left after cleaning that raise a gap flag.")


class SensorFlag(BaseModel):
    variable: str
    kind: Kind
    start: str
    end: str
    n_steps: int
    magnitude: float | None = Field(None, description="Level in sigma for shifts/spikes; share for missing.")
    evidence: str


class ChildResponse(BaseModel):
    child: str
    lag: int
    edge_sign: str
    edge_confidence: float
    mean_z_in_window: float
    expected_direction: int
    responded: bool


class PropagationCheck(BaseModel):
    variable: str
    kind: Kind
    start: str
    end: str
    shift_z: float
    children: list[ChildResponse]
    verdict: Verdict
    explanation: str


class VariableQuality(BaseModel):
    variable: str
    missing_fraction: float
    frozen_steps: int
    n_spikes: int
    spikes_corrected: int = Field(0, description="Spikes already replaced by ingestion before this analysis (not visible in the cleaned data).")
    reliability: float = Field(description="1 - share of rows affected by frozen/missing/spike problems (0-1).")
    flags: int


class SensorDiagnostics(BaseModel):
    variables: list[VariableQuality]
    flags: list[SensorFlag]
    propagation: list[PropagationCheck]
    warnings: list[str]
    limitations: list[str]


LIMITATIONS = [
    "A shift or drift in a variable with no reliable downstream variable cannot be classified as physical or "
    "sensor-related from this data; an independent measurement is needed.",
    "Propagation evidence depends on the discovered graph: missing or weak edges make a physical shift look like a sensor fault.",
    "Frozen detection assumes variables that normally change every step; forward-filled gaps look like frozen sensors.",
    "Thresholds are conventions, not calibrated error rates.",
]


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    out, start = [], None
    for i, m in enumerate(mask):
        if m and start is None:
            start = i
        if not m and start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, len(mask) - 1))
    return out


def _ts(index: pd.DatetimeIndex, i: int) -> str:
    return pd.Timestamp(index[i]).isoformat()


def diagnose(frame: pd.DataFrame, context: ContextModel | None, graph: CausalGraph | None,
             cfg: SensorConfig | None = None, raw_missing: dict[str, int] | None = None,
             guard: np.ndarray | None = None, spikes_corrected: dict[str, int] | None = None) -> SensorDiagnostics:
    cfg = cfg or SensorConfig()
    idx = pd.DatetimeIndex(frame.index)
    n = len(frame)
    n_ref = max(50, int(cfg.train_fraction * n))
    flags: list[SensorFlag] = []
    quality: list[VariableQuality] = []
    raw_missing = raw_missing or {}
    spikes_corrected = spikes_corrected or {}
    cols = [c for c in frame.columns if c in VARIABLE_BY_NAME]
    inputs = set(context.context_cols) if context is not None else {"load_setpoint_pct", "ambient_temp_c"}
    sensors = [c for c in cols if c not in inputs]  # plant inputs are commanded/external, not measured outputs

    affected = {c: np.zeros(n, dtype=bool) for c in cols}
    n_spikes = {c: 0 for c in cols}
    for c in cols:
        x = frame[c].to_numpy(dtype=float)
        d = np.diff(x)
        ref = d[:n_ref - 1]
        ref = ref[np.isfinite(ref)]
        p_zero = float((ref == 0).mean()) if ref.size else 1.0
        if c in sensors and p_zero <= cfg.natural_repeat_limit:
            for s, e in _runs(np.r_[False, d == 0]):
                if e - s + 1 >= cfg.frozen_min_steps:
                    affected[c][s - 1:e + 1] = True
                    miss = raw_missing.get(c, 0)
                    flags.append(SensorFlag(
                        variable=c, kind="frozen_or_filled", start=_ts(idx, s - 1), end=_ts(idx, e), n_steps=e - s + 2,
                        magnitude=None,
                        evidence=(f"{e - s + 2} identical consecutive readings; this variable normally changes every step."
                                  + (" Ingestion reported missing values for it, so this may be a forward-filled gap." if miss else
                                     " Consistent with a frozen or disconnected sensor."))))
        if c in sensors:  # long gaps that ingestion left unfilled (short ones are interpolated and cannot be seen here)
            for s, e in _runs(np.isnan(x)):
                if e - s + 1 >= cfg.gap_min_steps:
                    affected[c][s:e + 1] = True
                    flags.append(SensorFlag(variable=c, kind="missing", start=_ts(idx, s), end=_ts(idx, e), n_steps=e - s + 1,
                                            magnitude=None,
                                            evidence=f"{e - s + 1} consecutive readings are missing after cleaning (not filled). "
                                                     "Consistent with a disconnected sensor or a communication gap."))
        sd = 1.4826 * float(np.nanmedian(np.abs(ref - np.nanmedian(ref)))) if ref.size else 0.0
        if c in sensors and sd > 0:
            big = np.where(np.abs(d[:-1]) > cfg.spike_sigma * sd)[0]
            for i in big:  # d[i] = x[i+1]-x[i]; spike if x[i+2] returns near x[i]
                if abs(x[i + 2] - x[i]) < 0.5 * abs(d[i]):
                    n_spikes[c] += 1
                    affected[c][i + 1] = True
                    flags.append(SensorFlag(variable=c, kind="spike", start=_ts(idx, i + 1), end=_ts(idx, i + 1), n_steps=1,
                                            magnitude=round(float(abs(d[i]) / sd), 1),
                                            evidence=f"One reading jumps {abs(d[i]) / sd:.0f} robust sigmas and returns next step."))
        miss_frac = float(raw_missing.get(c, 0)) / max(n, 1)
        if miss_frac > cfg.missing_warn_fraction:
            flags.append(SensorFlag(variable=c, kind="missing", start=_ts(idx, 0), end=_ts(idx, n - 1), n_steps=int(raw_missing[c]),
                                    magnitude=round(miss_frac, 4),
                                    evidence=f"{miss_frac:.1%} of raw readings were missing before cleaning."))
        rel = float(np.clip(1.0 - affected[c].mean() - miss_frac, 0.0, 1.0))
        quality.append(VariableQuality(variable=c, missing_fraction=round(miss_frac, 4), frozen_steps=int(affected[c].sum()) - n_spikes[c],
                                       n_spikes=n_spikes[c], spikes_corrected=int(spikes_corrected.get(c, 0)), reliability=round(rel, 4),
                                       flags=sum(1 for f in flags if f.variable == c)))

    propagation: list[PropagationCheck] = []
    if context is not None and graph is not None:
        _, z = context.residual_z(frame[[c for c in context.columns_ if c in frame.columns]])
        if guard is not None:
            z = z.mask(pd.Series(np.asarray(guard, dtype=bool), index=z.index), np.nan)
        W = cfg.shift_window
        roll = z.rolling(W, min_periods=W // 2).mean()
        for c in sensors:
            if c not in roll.columns:
                continue
            m = roll[c].to_numpy(dtype=float)
            for sign in (1, -1):
                for s, e in _runs(np.nan_to_num(sign * m) > cfg.shift_z):
                    if e - s + 1 < cfg.min_episode_steps:
                        continue
                    seg = sign * m[s:e + 1]
                    final = float(np.nanmedian(seg[len(seg) // 2:]))
                    lo = int(np.argmax(seg >= 0.2 * final))
                    hi = int(np.argmax(seg >= 0.8 * final))
                    kind: Kind = "level_shift" if hi - lo <= cfg.fast_onset_steps else "drift"
                    flags.append(SensorFlag(variable=c, kind=kind, start=_ts(idx, s), end=_ts(idx, e), n_steps=e - s + 1,
                                            magnitude=round(sign * final, 2),
                                            evidence=f"Mean residual {sign * final:+.1f} sigma vs the operating-context expectation; "
                                                     f"onset took {hi - lo} steps."))
                    propagation.append(_propagation(c, kind, s, e, sign * final, z, graph, idx, cfg))
    warnings = []
    for c, k in spikes_corrected.items():
        if k and c in sensors:
            warnings.append(f"{c}: ingestion replaced {k} spike(s) before analysis; they are not visible in the cleaned data.")
    for p in propagation:
        if p.verdict in ("ambiguous_leaf", "inconsistent_with_physical"):
            warnings.append(f"{p.variable}: {p.explanation}")
    return SensorDiagnostics(variables=quality, flags=flags, propagation=propagation, warnings=warnings, limitations=LIMITATIONS)


def _propagation(var: str, kind: Kind, s: int, e: int, level: float, z: pd.DataFrame, graph: CausalGraph,
                 idx: pd.DatetimeIndex, cfg: SensorConfig) -> PropagationCheck:
    sgn = 1 if level > 0 else -1
    children: list[ChildResponse] = []
    for ed in graph.edges:
        if ed.source != var or ed.direction != "directed" or ed.confidence < cfg.child_min_confidence or ed.target not in z.columns:
            continue
        a, b = min(s + ed.lag, len(z) - 1), min(e + ed.lag, len(z) - 1)
        if b - a < 5:
            continue
        mean_z = float(np.nanmean(z[ed.target].to_numpy(dtype=float)[a:b + 1]))
        want = sgn * (1 if ed.sign == "+" else -1)
        children.append(ChildResponse(child=ed.target, lag=ed.lag, edge_sign=ed.sign, edge_confidence=round(ed.confidence, 3),
                                      mean_z_in_window=round(mean_z, 2), expected_direction=want,
                                      responded=bool(want * mean_z >= cfg.child_response_z)))
    if not children:
        verdict: Verdict = "ambiguous_leaf"
        text = (f"{kind.replace('_', ' ')} of {level:+.1f} sigma with no reliable downstream variable: it cannot be told apart "
                "from a biased or drifting sensor with this data. Confirm with an independent measurement.")
    else:
        k = sum(c.responded for c in children)
        if k == len(children):
            verdict, text = "corroborated_physical", (f"All {k} downstream variable(s) moved as the discovered edges predict, "
                                                      "which supports a physical change (not proof).")
        elif k == 0:
            verdict, text = "inconsistent_with_physical", (f"None of {len(children)} downstream variable(s) moved as expected; "
                                                           "a measurement fault in this sensor is suspected (or the edges are wrong).")
        else:
            verdict, text = "weakly_corroborated", f"{k} of {len(children)} downstream variables responded; evidence is mixed."
    return PropagationCheck(variable=var, kind=kind, start=_ts(idx, s), end=_ts(idx, e), shift_z=round(level, 2),
                            children=children, verdict=verdict, explanation=text)
