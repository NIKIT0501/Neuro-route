import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { clearCache } from "../api/client";

const KEY = "neuroroute.react.v1";
export interface Selection { datasetId: string | null; causalRunId: string | null; incidentId: string | null; apiBase: string }
const EMPTY: Selection = { datasetId: null, causalRunId: null, incidentId: null, apiBase: "" };
const load = (): Selection => { try { return { ...EMPTY, ...JSON.parse(localStorage.getItem(KEY) || "{}") }; } catch { return EMPTY; } };

interface Ctx extends Selection { set: (p: Partial<Selection>) => void; selectRun: (datasetId: string, causalRunId: string, incidentId?: string | null) => void; reset: () => void }
const C = createContext<Ctx | null>(null);

export function SelectionProvider({ children }: { children: ReactNode }) {
  const [s, setS] = useState<Selection>(load);
  const persist = (n: Selection) => { try { localStorage.setItem(KEY, JSON.stringify(n)); } catch { /* storage may be unavailable */ } return n; };
  const set = useCallback((p: Partial<Selection>) => setS((o) => persist({ ...o, ...p })), []);
  const selectRun = useCallback((datasetId: string, causalRunId: string, incidentId: string | null = null) => { clearCache(); setS((o) => persist({ ...o, datasetId, causalRunId, incidentId })); }, []);
  const reset = useCallback(() => { clearCache(); setS((o) => persist({ ...EMPTY, apiBase: o.apiBase })); }, []);
  const v = useMemo(() => ({ ...s, set, selectRun, reset }), [s, set, selectRun, reset]);
  return <C.Provider value={v}>{children}</C.Provider>;
}
export const useSelection = () => { const c = useContext(C); if (!c) throw new Error("SelectionProvider missing"); return c; };
