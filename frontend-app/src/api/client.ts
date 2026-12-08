import type * as T from "./types";

const ENV_BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? "";
const KEY = "neuroroute.react.v1";

export class ApiError extends Error {
  status: number; issues: string[]; path: string;
  constructor(status: number, message: string, path: string, issues: string[] = []) { super(message); this.status = status; this.path = path; this.issues = issues; }
}

export function apiBase(): string {
  let override = "";
  try { override = JSON.parse(localStorage.getItem(KEY) || "{}").apiBase || ""; } catch { /* ignore */ }
  const b = override || ENV_BASE || window.location.origin;
  return b.replace(/\/+$/, "") + "/api/v1";
}

export interface CallRecord { t: number; method: string; path: string; status: number; ms: number }
export const callLog: CallRecord[] = [];

type Q = Record<string, string | number | boolean | undefined | null>;
const qs = (q?: Q) => { const p = new URLSearchParams(); Object.entries(q || {}).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== "") p.append(k, String(v)); }); const s = p.toString(); return s ? `?${s}` : ""; };

async function request<R>(method: string, path: string, opts: { query?: Q; body?: unknown; form?: FormData } = {}): Promise<R> {
  const init: RequestInit = { method, headers: { Accept: "application/json" } };
  if (opts.form) init.body = opts.form;
  else if (opts.body !== undefined) { (init.headers as Record<string, string>)["Content-Type"] = "application/json"; init.body = JSON.stringify(opts.body); }
  const t0 = performance.now();
  let res: Response;
  try { res = await fetch(apiBase() + path + qs(opts.query), init); }
  catch { callLog.push({ t: Date.now(), method, path, status: 0, ms: performance.now() - t0 }); throw new ApiError(0, "Cannot reach the API. Start the server with: python run.py serve", path); }
  callLog.push({ t: Date.now(), method, path, status: res.status, ms: performance.now() - t0 });
  if (callLog.length > 300) callLog.shift();
  const text = await res.text();
  let data: unknown = null;
  if (text) { try { data = JSON.parse(text); } catch { data = { message: text.slice(0, 300) }; } }
  if (!res.ok) { const d = (data || {}) as { message?: string; issues?: string[] }; throw new ApiError(res.status, d.message || `Request failed (HTTP ${res.status})`, path, d.issues || []); }
  return data as R;
}

const cache = new Map<string, Promise<unknown>>();
function cached<R>(path: string, query?: Q): Promise<R> {
  const key = path + qs(query);
  if (!cache.has(key)) cache.set(key, request<R>("GET", path, { query }).catch((e) => { cache.delete(key); throw e; }));
  return cache.get(key) as Promise<R>;
}
export const clearCache = () => cache.clear();

export const api = {
  health: () => request<T.HealthInfo>("GET", "/health"),
  datasets: () => request<{ items: T.DatasetSummary[] }>("GET", "/datasets").then((r) => r.items),
  dataset: (id: string) => cached<T.DatasetDetail>(`/datasets/${id}`),
  stats: (id: string) => cached<T.DatasetStats>(`/datasets/${id}/statistics`),
  preview: (id: string, rows = 20, offset = 0, source = "raw") => request<T.Preview>("GET", `/datasets/${id}/preview`, { query: { source, rows, offset } }),
  generate: (name: string, seed: number, n_steps: number) => request<T.DatasetDetail>("POST", "/datasets/generate", { body: { name, seed, n_steps } }),
  /** Multipart upload with real progress events (fetch cannot report upload progress). */
  upload: (metrics: File, events: File | null, name: string, onProgress: (frac: number) => void) => new Promise<T.DatasetDetail>((resolve, reject) => {
    const f = new FormData(); f.append("metrics_file", metrics); if (events) f.append("events_file", events); if (name.trim()) f.append("name", name.trim());
    const x = new XMLHttpRequest(), t0 = performance.now(); x.open("POST", apiBase() + "/datasets/upload"); x.setRequestHeader("Accept", "application/json");
    x.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    x.onerror = () => reject(new ApiError(0, "Cannot reach the API. Start the server with: python run.py serve", "/datasets/upload"));
    x.onload = () => { callLog.push({ t: Date.now(), method: "POST", path: "/datasets/upload", status: x.status, ms: performance.now() - t0 }); let d: { message?: string; issues?: string[] } = {}; try { d = JSON.parse(x.responseText); } catch { /* not json */ }
      if (x.status >= 200 && x.status < 300) resolve(d as unknown as T.DatasetDetail); else reject(new ApiError(x.status, d.message || `Upload failed (HTTP ${x.status})`, "/datasets/upload", d.issues || [])); };
    x.send(f);
  }),
  anomalyRun: (datasetId: string) => request<{ run_id: string }>("POST", `/datasets/${datasetId}/anomaly-runs`, { body: {} }),
  causalRun: (datasetId: string, anomalyRunId: string) => request<{ run_id: string }>("POST", `/datasets/${datasetId}/causal-runs`, { body: { anomaly_run_id: anomalyRunId, evaluate: false } }),
  causalRuns: (datasetId: string) => request<{ items: T.CausalRunItem[] }>("GET", `/datasets/${datasetId}/causal-runs`).then((r) => r.items),
  dashboard: (run: string, incident?: string | null) => cached<T.Dashboard>(`/causal-runs/${run}/dashboard`, { incident_id: incident || undefined, top_anomalies: 100 }),
  graph: (run: string) => cached<T.GraphView>(`/causal-runs/${run}/graph`),
  rootCauses: (run: string) => cached<T.RootCausePage>(`/causal-runs/${run}/root-causes`, { limit: 100 }),
  variable: (run: string, v: string) => cached<T.VariableRelations>(`/causal-runs/${run}/variables/${v}`),
  edge: (run: string, s: string, t: string) => cached<T.EdgeEvidence>(`/causal-runs/${run}/edges/${s}/${t}`),
  diagnostics: (run: string) => cached<T.SensorDiagnostics>(`/causal-runs/${run}/sensor-diagnostics`),
  anomalies: (anomalyRun: string, q: Q) => request<{ items: T.Anomaly[]; total: number }>("GET", `/anomaly-runs/${anomalyRun}/anomalies`, { query: q }),
  createScenario: (run: string, body: unknown) => request<{ scenario_id: string }>("POST", `/causal-runs/${run}/scenarios`, { body }),
  simulate: (scenarioId: string, body: unknown) => request<T.WhatIfResult>("POST", `/scenarios/${scenarioId}/simulations`, { body }),
  compare: (run: string, body: unknown) => request<T.ComparisonResult>("POST", `/causal-runs/${run}/comparisons`, { body }),
  optimize: (run: string, incident: string | null) => request<T.OptimizationResult>("POST", `/causal-runs/${run}/optimizations`, { body: { incident_id: incident } }),
  simulations: (run: string) => request<{ items: T.SimListItem[] }>("GET", `/causal-runs/${run}/simulations`, { query: { limit: 100 } }).then((r) => r.items),
  scenarios: (run: string) => request<{ items: T.ScenarioDetail[] }>("GET", `/causal-runs/${run}/scenarios`).then((r) => r.items),
  simulation: (id: string) => request<T.WhatIfResult & Record<string, unknown>>("GET", `/simulations/${id}`),
  explanation: (id: string) => request<T.Explanation>("GET", `/simulations/${id}/explanation`),
};
