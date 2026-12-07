// Thin client for the NeuroRoute REST API. Every call is logged so the API & System Status screen can show real latency.
import { store } from "./store.js";

export const callLog = [];            // newest last, capped
const MAX_LOG = 300;
const cache = new Map();

export class ApiError extends Error {
  constructor(status, body, path) {
    super((body && body.message) || (status ? `Request failed (HTTP ${status})` : "Cannot reach the API"));
    this.status = status; this.body = body || null; this.path = path;
    this.issues = (body && body.issues) || [];
    this.detail = (body && body.detail) || null;
  }
}

export const baseUrl = () => (store.get().apiBase || window.location.origin).replace(/\/+$/, "") + "/api/v1";

function qs(query) {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(query || {})) {
    if (v == null || v === "") continue;
    if (Array.isArray(v)) v.forEach((x) => p.append(k, x)); else p.append(k, v);
  }
  const s = p.toString();
  return s ? `?${s}` : "";
}

export async function request(method, path, { query, body, form } = {}) {
  const url = baseUrl() + path + qs(query);
  const init = { method, headers: { Accept: "application/json" } };
  if (form) init.body = form;
  else if (body !== undefined) { init.headers["Content-Type"] = "application/json"; init.body = JSON.stringify(body); }
  const t0 = performance.now();
  let res;
  try { res = await fetch(url, init); }
  catch (e) {
    log(method, path, 0, performance.now() - t0);
    throw new ApiError(0, { message: "Cannot reach the API. Is the server running? (python run.py serve)" }, path);
  }
  const ms = performance.now() - t0;
  log(method, path, res.status, ms);
  let data = null;
  const text = await res.text();
  if (text) { try { data = JSON.parse(text); } catch { data = { message: text.slice(0, 300) }; } }
  if (!res.ok) throw new ApiError(res.status, data, path);
  return data;
}

function log(method, path, status, ms) {
  callLog.push({ t: new Date(), method, path, status, ms });
  if (callLog.length > MAX_LOG) callLog.shift();
}

export const api = {
  get: (path, query) => request("GET", path, { query }),
  post: (path, body, query) => request("POST", path, { body, query }),
  upload: (path, form) => request("POST", path, { form }),
  /** GET with an in-memory cache; reads are deterministic for a given run, so this only saves round trips. */
  async cached(path, query) {
    const key = path + qs(query);
    if (!cache.has(key)) {
      const p = request("GET", path, { query }).catch((e) => { cache.delete(key); throw e; });
      cache.set(key, p);
    }
    return cache.get(key);
  },
  clearCache: () => cache.clear(),
};

export function describeError(e) {
  if (!(e instanceof ApiError)) return { title: "Something went wrong", message: String(e && e.message || e), issues: [] };
  const titles = { 0: "API unreachable", 404: "Not found", 409: "Conflict", 413: "File too large", 422: "The request was rejected", 500: "Server error" };
  return { title: titles[e.status] || `Request failed (${e.status})`, message: e.message, issues: e.issues, detail: e.detail };
}
