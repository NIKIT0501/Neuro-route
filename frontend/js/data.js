// Shared data access for the screens: current selection, dashboard loading, and the one-click demo pipeline.
import { api } from "./api.js";
import { store } from "./store.js";
import { labels } from "./ui.js";

export const sel = () => store.get();
export const hasRun = () => !!store.get().causalRunId;

export function registerLabels(nodes) { (nodes || []).forEach((n) => labels.set(n.id, n.label)); }

/** One response with overview, graph, anomaly summary, what-if inputs, explanation, pipeline. */
export async function loadDashboard({ incidentId, includeOptimization = false } = {}) {
  const { causalRunId } = store.get();
  const inc = incidentId === undefined ? store.get().incidentId : incidentId;
  const d = await api.cached(`/causal-runs/${causalRunId}/dashboard`, { incident_id: inc || undefined, include_optimization: includeOptimization, top_anomalies: 100 });
  registerLabels(d.causal_graph.nodes);
  if (!store.get().incidentId && d.overview.selected_incident_id) store.set({ incidentId: d.overview.selected_incident_id });
  return d;
}

export const loadGraph = (query) => api.cached(`/causal-runs/${store.get().causalRunId}/graph`, query).then((g) => { registerLabels(g.nodes); return g; });

export async function loadRootCauses() {
  const r = await api.cached(`/causal-runs/${store.get().causalRunId}/root-causes`, { limit: 100 });
  return r;
}

/** Make sure human labels are known even on screens that do not load the graph. */
export async function ensureLabels() { if (!labels.size && hasRun()) { try { await loadGraph({}); } catch { /* labels are cosmetic */ } } }

export function selectRun(datasetId, causalRunId, incidentId = null) {
  api.clearCache(); labels.clear();
  store.set({ datasetId, causalRunId, incidentId });
}

/** Run anomaly detection and causal discovery on an existing dataset, then select the new run. */
export async function analyseDataset(datasetId, onStep = () => {}, firstStep = 1) {
  onStep(firstStep, "run");
  const an = await api.post(`/datasets/${datasetId}/anomaly-runs`, {});
  onStep(firstStep, "done"); onStep(firstStep + 1, "run");
  const cr = await api.post(`/datasets/${datasetId}/causal-runs`, { anomaly_run_id: an.run_id, evaluate: false });
  onStep(firstStep + 1, "done"); onStep(firstStep + 2, "run");
  const rc = await api.get(`/causal-runs/${cr.run_id}/root-causes`, { limit: 100 });
  const first = (rc.items.find((i) => i.kind === "failure") || rc.items[0] || {}).id || null;
  selectRun(datasetId, cr.run_id, first);
  onStep(firstStep + 2, "done");
  return { datasetId, causalRunId: cr.run_id, incidentId: first };
}

/** Generate synthetic plant data, then analyse it. */
export async function bootstrap({ seed = 11, n_steps = 6000, name } = {}, onStep = () => {}) {
  onStep(0, "run");
  const ds = await api.post("/datasets/generate", { name: name || `Synthetic plant (seed ${seed})`, seed, n_steps });
  onStep(0, "done");
  return analyseDataset(ds.id, onStep, 1);
}

/** API health with a short latency history (shared by the top bar and the status screens). */
export const health = { ok: null, history: [], info: null, listeners: new Set() };
export async function pollHealth() {
  const t0 = performance.now();
  try { health.info = await api.get("/health"); health.ok = true; health.history.push(performance.now() - t0); }
  catch { health.ok = false; health.history.push(NaN); }
  if (health.history.length > 40) health.history.shift();
  health.listeners.forEach((f) => f());
}
