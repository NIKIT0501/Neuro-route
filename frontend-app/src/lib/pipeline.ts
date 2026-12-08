import { api } from "../api/client";

export type StepState = "idle" | "run" | "done" | "error";
/** Run anomaly detection then causal discovery on a dataset; resolves with the new run and the first failure incident. */
export async function analyseDataset(datasetId: string, onStep: (i: number, s: StepState) => void, first = 0) {
  onStep(first, "run"); const an = await api.anomalyRun(datasetId); onStep(first, "done");
  onStep(first + 1, "run"); const cr = await api.causalRun(datasetId, an.run_id); onStep(first + 1, "done");
  onStep(first + 2, "run"); const rc = await api.rootCauses(cr.run_id);
  const incident = (rc.items.find((i) => i.kind === "failure") ?? rc.items[0])?.id ?? null; onStep(first + 2, "done");
  return { datasetId, causalRunId: cr.run_id, incidentId: incident };
}
export async function generateAndAnalyse(opts: { name: string; seed: number; n_steps: number }, onStep: (i: number, s: StepState) => void) {
  onStep(0, "run"); const ds = await api.generate(opts.name, opts.seed, opts.n_steps); onStep(0, "done");
  return analyseDataset(ds.id, onStep, 1);
}
