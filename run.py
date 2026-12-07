"""NeuroRoute / CausalTwin launcher. Cross-platform, standard library only.

    python run.py setup       create backend/.venv and install requirements
    python run.py test        run the full test suite (399 tests)
    python run.py demo        generate data, run the whole pipeline, print the dashboard summary (about 1 min)
    python run.py serve       start the API at http://127.0.0.1:8000  (docs at /docs)
    python run.py evaluate    Phase 9 benchmark on 2 fresh seeds, then rebuild the three reports (about 5 min)
    python run.py benchmark   Phase 8 performance benchmark
    python run.py all         setup, test, demo

Uses `python -m ...` only (no .exe launchers). Does not change any OS security setting.
"""

import os
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
VENV = BACKEND / ".venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(args: list[str], cwd: Path = BACKEND) -> None:
    env = dict(os.environ, PYTHONPATH=str(BACKEND))
    print(">", " ".join(map(str, args)), flush=True)
    if subprocess.call([str(a) for a in args], cwd=cwd, env=env) != 0:
        sys.exit("command failed")


def py() -> Path:
    if not PY.exists():
        sys.exit("No environment yet. Run:  python run.py setup")
    return PY


def setup() -> None:
    if sys.version_info < (3, 11):
        sys.exit("Python 3.11+ required")
    if not PY.exists():
        print("creating", VENV)
        venv.EnvBuilder(with_pip=True).create(VENV)
    run([PY, "-m", "pip", "install", "--upgrade", "pip"])
    run([PY, "-m", "pip", "install", "-r", "requirements.txt"])
    env_file, example = BACKEND / ".env", BACKEND / ".env.example"
    if not env_file.exists() and example.exists():
        env_file.write_text(example.read_text())


DEMO = '''
import json, tempfile, warnings
warnings.filterwarnings("ignore")
from pathlib import Path
from fastapi.testclient import TestClient
from app.api import deps
from app.data.storage.files import DatasetStorage
from app.database.session import make_engine, make_session_factory
from app.main import app
from app.services.anomaly_service import AnomalyService
from app.services.causal_service import CausalService
from app.services.dashboard_service import DashboardService
from app.services.dataset_service import DatasetService
from app.services.intervention_service import InterventionService
from app.services.reliability_service import ReliabilityService
ds = DatasetService(DatasetStorage(Path(tempfile.mkdtemp())), make_session_factory(make_engine("sqlite://")))
an = AnomalyService(ds); ca = CausalService(an); iv = InterventionService(ca); rs = ReliabilityService(iv)
app.dependency_overrides.update({deps.get_dataset_service: lambda: ds, deps.get_anomaly_service: lambda: an, deps.get_causal_service: lambda: ca,
    deps.get_intervention_service: lambda: iv, deps.get_reliability_service: lambda: rs, deps.get_dashboard_service: lambda: DashboardService(rs)})
c = TestClient(app); A = "/api/v1"
print("1 data input + quality: generating synthetic plant data (seed 11, 6000 rows)")
d = c.post(A + "/datasets/generate", json={"seed": 11, "n_steps": 6000}).json()["id"]
print("2 anomaly detection"); c.post(A + f"/datasets/{d}/anomaly-runs", json={})
print("3 causal discovery + root cause"); run = c.post(A + f"/datasets/{d}/causal-runs", json={"evaluate": False}).json()["run_id"]
inc = next(i["id"] for i in c.get(A + f"/causal-runs/{run}/root-causes").json()["items"] if i["kind"] == "failure")
print("4 confidence, what-if, optimization, recommendation (incident %s)" % inc)
j = c.get(A + f"/causal-runs/{run}/dashboard", params={"incident_id": inc, "include_optimization": "true"}).json()
o, e = j["overview"], j["optimization"]
print()
print("Incidents:", [(i["id"], i["top_root_candidate"]) for i in o["incidents"]])
print("Run reliability:", o["reliability_overall"], "(limiting:", o["reliability_limiting_component"] + ")")
print("Optimizer status:", e["status"], "| target probability:", e["target_probability"])
for i in e["selected_interventions"]:
    print("  change %s from %s to %s %s" % (i["variable"], i["current_value"], i["proposed_value"], i["unit"]))
print("Recommendation confidence:", e["recommendation_reliability"]["overall"])
print("Causal statement:", j["explanation"]["causal_statement"])
out = Path("..") / "demo_dashboard_response.json"
out.write_text(json.dumps(j, indent=1)); print("Full dashboard JSON:", out)
'''


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "setup":
        setup()
    elif cmd == "test":
        run([py(), "-m", "pytest", "-q"])
    elif cmd == "demo":
        run([py(), "-c", DEMO])
    elif cmd == "serve":
        print("UI: http://127.0.0.1:8000/app/   API: http://127.0.0.1:8000   docs: http://127.0.0.1:8000/docs   (Ctrl+C to stop)")
        run([py(), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"])
    elif cmd == "evaluate":
        out = ROOT / "evaluation" / "phase9_rerun"
        run([py(), "-m", "app.evaluation.run", "--seeds", "75757", "76767", "--out-dir", out, "--workers", "2"])
        run([py(), "-m", "app.evaluation.report", "--in-dir", out, "--out-dir", out])
    elif cmd == "benchmark":
        run([py(), "-m", "app.perf.benchmark", "--seed", "42", "--n-steps", "10000", "--out", ROOT / "evaluation" / "performance_rerun.md"])
    elif cmd == "all":
        setup()
        run([py(), "-m", "pytest", "-q"])
        run([py(), "-c", DEMO])
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
