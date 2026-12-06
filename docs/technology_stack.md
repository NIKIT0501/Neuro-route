# Technology Stack

> Status: **PROPOSED**. Compatibility was checked against PyPI metadata on 2026-12-05 for **CPython 3.14**. Re-verify with `pip install --dry-run` before adding each package.

## Compatibility check (Python 3.14)

| Package | Latest checked | 3.14 status | Verdict |
|---|---|---|---|
| numpy | 2.5.5 | cp314 wheels | Use |
| pandas | 3.1.2 | cp314 wheels | Use |
| scipy | 1.18.1 | cp314 wheels | Use |
| scikit-learn | 1.9.1 | cp314 wheels | Use (IsolationForest, Ridge) |
| statsmodels | 0.15.0 | cp314 wheels | Use (VAR/Granger baseline, tests) |
| networkx | 3.7 | pure Python, supports 3.14 (excludes 3.14.1 only) | Use for graph ops |
| SQLAlchemy | 2.1.x | wheels + pure Python | Use with SQLite |
| python-multipart | 0.0.34 | supports 3.14 | Needed for file upload |
| pyarrow | 26.x | cp314 wheels | Optional (Parquet) |
| **DoWhy** | 0.14 | **requires Python <3.14** | **Blocked** |
| **ruptures** | 1.1.10 | **requires Python <3.14** | **Blocked** (use own CUSUM) |
| causal-learn | 0.1.4.8 | no 3.14 classifier, heavy dependency tree | Avoid in MVP; optional benchmark only |
| EconML | 0.17.1 | wheels exist | Skip: heavy, solves heterogeneous treatment effects we do not need |
| tigramite (PCMCI) | 5.2.x | no 3.14 classifier | Avoid; implement a PCMCI-lite ourselves |
| pgmpy | 1.1.2 | supports <3.15 | Skip (not needed) |
| NOTEARS | no maintained pip package | n/a | Skip; weak on time-series, hard to tune |

## Recommended stack

**Backend**: Python 3.14 · FastAPI · Pydantic v2 · pydantic-settings (already installed) · SQLAlchemy 2 + SQLite · python-multipart
**Data/ML**: NumPy · pandas · SciPy · scikit-learn · statsmodels · networkx
**Causal**: **in-house, lightweight engine** built on NumPy/SciPy/statsmodels (lagged PC-style discovery, ridge structural equations, simulation)
**Frontend**: React + Vite + TypeScript + Tailwind CSS · React Flow (causal graph) · Recharts (time series)
**Testing**: pytest · httpx (installed) · Vitest (frontend, optional)
**Infra**: Git/GitHub · `.env` configuration. No Docker for the MVP.

## Why this stack

- **Own the causal core.** The libraries that would normally do it (DoWhy, tigramite, causal-learn) are not safely installable on 3.14. A small, transparent engine (~500 lines) is also easier to explain to judges and to test against ground truth.
- **SQLite over PostgreSQL**: zero setup on Windows, single file, enough for a single-user demo. SQLAlchemy keeps a later switch cheap.
- **statsmodels** adds credible baselines (Granger/VAR) to compare against, which strengthens the "beyond correlation" story.
- **React Flow + Recharts** are standard, well-documented, and map directly to the two main visuals (graph, time series).

## Rejected / deferred

| Option | Reason |
|---|---|
| DoWhy | Python <3.14 only; its main value (refutation tests) is re-implemented simply (placebo, random common cause) |
| EconML | Heavy, aimed at treatment-effect heterogeneity |
| PyTorch / deep causal models | Unnecessary complexity and install size |
| PostgreSQL | Setup cost with no MVP benefit |
| Docker | Not needed for a local demo; revisit in Phase 9 if deploying |

## Fallback if a 3.14 wheel is missing

Preferred: pin an older compatible version of that package. Last resort (needs your approval, since it changes your environment): a second venv on Python 3.12/3.13. Nothing in the plan requires this today.

## Frontend note

Versions for React, Vite, Tailwind, `@xyflow/react` and Recharts are not pinned here; pick current stable releases at Phase 7 and record them in `package.json`. Node.js 20+ is required on the dev machine.
