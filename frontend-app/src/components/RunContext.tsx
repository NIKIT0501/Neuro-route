import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { Database, Sparkles } from "lucide-react";
import { api } from "../api/client";
import type { Dashboard } from "../api/types";
import { useSelection } from "../store/selection";
import { useAsync } from "../lib/hooks";
import { CausalPlayground } from "./art/Interactive";
import { Button, CardSkeleton, EmptyState, ErrorBlock } from "./ui";
import { GlowArt } from "./art/Glow";
import { GenerateModal } from "./GenerateModal";

/** Dashboard for the selected run + incident. Every analysis page is built on this one response. */
export function useDashboard() {
  const sel = useSelection();
  const a = useAsync(() => (sel.causalRunId ? api.dashboard(sel.causalRunId, sel.incidentId) : Promise.resolve(null)), [sel.causalRunId, sel.incidentId]);
  useEffect(() => { // adopt the server's default incident the first time
    const d = a.data; if (d && !sel.incidentId && d.overview.selected_incident_id) sel.set({ incidentId: d.overview.selected_incident_id });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [a.data]);
  return { ...a, sel };
}

export function labelMap(d: Dashboard | null): Record<string, string> {
  const m: Record<string, string> = {}; d?.causal_graph.nodes.forEach((n) => { m[n.id] = n.label; }); return m;
}

/** Wraps a page: shows loading, errors, or the "no analysis yet" empty state with real next actions. */
export function RunGate({ children, what }: { children: (d: Dashboard, labels: Record<string, string>, reload: () => void) => ReactNode; what: string }) {
  const { data, loading, error, reload, sel } = useDashboard();
  const [gen, setGen] = useState(false);
  if (!sel.causalRunId) return (
    <div className="card"><EmptyState art={<GlowArt kind="network" />} title="No analysis yet" text={`${what} needs a dataset that has been analysed. Generate the synthetic plant, or upload your own CSV in the Data Explorer.`}
      action={<div className="row" style={{ justifyContent: "center" }}><Button variant="primary" icon={<Sparkles size={15} />} onClick={() => setGen(true)}>Generate sample plant</Button><Link to="/data"><Button icon={<Database size={15} />}>Open Data Explorer</Button></Link></div>} />
      <div style={{ borderTop: "1px solid var(--border)" }}><CausalPlayground /></div>
      <GenerateModal open={gen} onClose={() => setGen(false)} /></div>
  );
  if (loading && !data) return <div className="grid"><div className="c-8"><CardSkeleton rows={6} /></div><div className="c-4"><CardSkeleton /></div></div>;
  if (error) return <ErrorBlock error={error} onRetry={reload} />;
  if (!data) return null;
  return <>{children(data, labelMap(data), reload)}</>;
}
