import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { useAuth } from "./auth";

/* A project is a bookmark to an analysis that already lives on the server (dataset + analysis run), plus
   a name, a note and a pin. It is stored per person, in this browser. */
export interface Project { id: string; name: string; datasetId: string; runId: string; note: string; pinned: boolean; createdAt: string; openedAt: string }
const key = (uid: string) => `neuroroute.projects.v1.${uid}`;
const load = (uid: string | null): Project[] => { if (!uid) return []; try { return JSON.parse(localStorage.getItem(key(uid)) || "[]"); } catch { return []; } };

interface Ctx {
  projects: Project[];
  upsert: (p: { name: string; datasetId: string; runId: string }) => void;
  patch: (id: string, p: Partial<Pick<Project, "name" | "note" | "pinned">>) => void;
  remove: (id: string) => void;
}
const C = createContext<Ctx | null>(null);

export function ProjectsProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth(), uid = user?.id ?? null;
  const [list, setList] = useState<Project[]>(() => load(uid)), [owner, setOwner] = useState(uid);
  if (owner !== uid) { setOwner(uid); setList(load(uid)); }
  const commit = useCallback((fn: (p: Project[]) => Project[]) => setList((cur) => { const n = fn(cur); if (uid) { try { localStorage.setItem(key(uid), JSON.stringify(n)); } catch { /* ignore */ } } return n; }), [uid]);

  const upsert: Ctx["upsert"] = useCallback(({ name, datasetId, runId }) => {
    const now = new Date().toISOString();
    commit((cur) => cur.some((p) => p.runId === runId)
      ? cur.map((p) => (p.runId === runId ? { ...p, openedAt: now } : p))
      : [{ id: "p_" + Math.random().toString(36).slice(2, 10), name, datasetId, runId, note: "", pinned: false, createdAt: now, openedAt: now }, ...cur]);
  }, [commit]);
  const patch: Ctx["patch"] = useCallback((id, p) => commit((cur) => cur.map((x) => (x.id === id ? { ...x, ...p } : x))), [commit]);
  const remove = useCallback((id: string) => commit((cur) => cur.filter((x) => x.id !== id)), [commit]);
  const v = useMemo(() => ({ projects: list, upsert, patch, remove }), [list, upsert, patch, remove]);
  return <C.Provider value={v}>{children}</C.Provider>;
}
export const useProjects = () => { const c = useContext(C); if (!c) throw new Error("ProjectsProvider missing"); return c; };
