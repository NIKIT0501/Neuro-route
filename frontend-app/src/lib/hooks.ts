import { useCallback, useEffect, useRef, useState } from "react";

export interface Async<T> { data: T | null; error: Error | null; loading: boolean; reload: () => void }
/** Run an async loader whenever `deps` change. Stale responses are ignored. */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[]): Async<T> {
  const [state, setState] = useState<{ data: T | null; error: Error | null; loading: boolean }>({ data: null, error: null, loading: true });
  const [tick, setTick] = useState(0);
  const id = useRef(0);
  useEffect(() => {
    const mine = ++id.current;
    setState((s) => ({ ...s, loading: true, error: null }));
    fn().then((data) => { if (mine === id.current) setState({ data, error: null, loading: false }); })
      .catch((error: Error) => { if (mine === id.current) setState({ data: null, error, loading: false }); });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);
  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { ...state, reload };
}

export function useHealth() {
  const [ok, setOk] = useState<boolean | null>(null);
  const [ms, setMs] = useState<number | null>(null);
  useEffect(() => {
    let alive = true;
    const run = async () => {
      const { api } = await import("../api/client");
      const t0 = performance.now();
      try { await api.health(); if (alive) { setOk(true); setMs(performance.now() - t0); } } catch { if (alive) { setOk(false); setMs(null); } }
    };
    run(); const i = setInterval(run, 15000);
    return () => { alive = false; clearInterval(i); };
  }, []);
  return { ok, ms };
}

export const fmt = (v: number | null | undefined, d = 2) => v == null || Number.isNaN(v) ? "n/a" : Math.abs(v) >= 1000 ? v.toLocaleString(undefined, { maximumFractionDigits: 0 }) : Number(v.toFixed(d)).toString();
export const pct = (v: number | null | undefined, d = 0) => v == null ? "n/a" : `${(v * 100).toFixed(d)}%`;
export const titleCase = (s: string) => s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
export const when = (iso: string | null | undefined) => { if (!iso) return "n/a"; const d = new Date(iso); return isNaN(+d) ? iso : d.toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }); };
export const ago = (iso: string) => { const s = (Date.now() - +new Date(iso.endsWith("Z") ? iso : iso + "Z")) / 1000; if (isNaN(s)) return iso; if (s < 60) return "just now"; if (s < 3600) return `${Math.floor(s / 60)} min ago`; if (s < 86400) return `${Math.floor(s / 3600)} h ago`; return `${Math.floor(s / 86400)} d ago`; };
