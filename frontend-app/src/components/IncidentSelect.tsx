import type { Incident } from "../api/types";
import { Select } from "./ui";
import { useSelection } from "../store/selection";
import { titleCase, when } from "../lib/hooks";

export function IncidentSelect({ incidents, labels }: { incidents: Incident[]; labels: Record<string, string> }) {
  const sel = useSelection();
  if (!incidents.length) return null;
  const cur = sel.incidentId ?? incidents[0].id;
  return <div style={{ minWidth: 260 }}><Select aria-label="Incident" value={cur} onChange={(v) => sel.set({ incidentId: v })}
    options={incidents.map((i) => ({ value: i.id, label: `${titleCase(i.id)} · ${i.top_root_candidate ? labels[i.top_root_candidate] ?? i.top_root_candidate : i.kind} · ${when(i.start)}` }))} /></div>;
}
