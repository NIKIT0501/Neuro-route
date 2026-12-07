// Small persisted store: selection (dataset / run / incident) and user settings.
const KEY = "neuroroute.ui.v1";
const defaults = {
  apiBase: "",                 // empty = same origin as the page
  datasetId: null, causalRunId: null, incidentId: null,
  theme: "light", density: "comfortable", reduceMotion: false, sidebarCollapsed: false,
  graphMinConfidence: 0, graphEdgeLabels: true,
};
let state = { ...defaults };
try { state = { ...defaults, ...JSON.parse(localStorage.getItem(KEY) || "{}") }; } catch { /* private mode or corrupt value: use defaults */ }
const subs = new Set();

export const store = {
  get: () => state,
  set(patch) {
    state = { ...state, ...patch };
    try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* storage unavailable: keep in memory */ }
    subs.forEach((fn) => fn(state, patch));
  },
  subscribe(fn) { subs.add(fn); return () => subs.delete(fn); },
  resetSelection() { this.set({ datasetId: null, causalRunId: null, incidentId: null }); },
  resetAll() { this.set({ ...defaults }); },
};
