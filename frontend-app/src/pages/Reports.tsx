import { useMemo, useState } from "react";
import { Download, Printer, Search } from "lucide-react";
import { api } from "../api/client";
import { Badge, Button, Card, CardSkeleton, EmptyState, ErrorBlock, PageHead, Segmented, useToast } from "../components/ui";
import { useSelection } from "../store/selection";
import { ago, titleCase, useAsync, when } from "../lib/hooks";
import { kindLabel } from "../lib/text";

type Row = { kind: string; id: string; summary: string; at: string; status: string };
const save = (name: string, mime: string, body: string) => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([body], { type: mime })); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); };
const csvCell = (v: string) => `"${v.replace(/"/g, '""')}"`;

export default function Reports() {
  const sel = useSelection(), toast = useToast();
  const [q, setQ] = useState(""), [kind, setKind] = useState("all");
  const data = useAsync(async () => {
    if (!sel.causalRunId || !sel.datasetId) return null;
    const [runs, sims, scs] = await Promise.all([api.causalRuns(sel.datasetId), api.simulations(sel.causalRunId), api.scenarios(sel.causalRunId)]);
    const rows: Row[] = [
      ...runs.map((r) => ({ kind: "analysis", id: r.run_id, summary: `${r.n_edges} causal edges, ${r.n_incidents} incidents`, at: r.created_at, status: r.status })),
      ...sims.map((s) => ({ kind: s.kind, id: s.simulation_id, summary: s.summary, at: s.created_at, status: s.status })),
      ...scs.map((s) => ({ kind: "scenario", id: s.scenario_id, summary: `${s.name}: ${s.interventions.map((i) => `${i.variable} ${i.type} ${i.value}`).join(", ")}`, at: s.created_at, status: "saved" })),
    ].sort((a, b) => +new Date(b.at) - +new Date(a.at));
    return rows;
  }, [sel.causalRunId, sel.datasetId]);
  const kinds = useMemo(() => ["all", ...Array.from(new Set((data.data ?? []).map((r) => r.kind)))], [data.data]);
  const rows = (data.data ?? []).filter((r) => (kind === "all" || r.kind === kind) && (!q || (r.summary + r.id + r.kind).toLowerCase().includes(q.toLowerCase())));

  const exportJson = () => { save("causyx-report.json", "application/json", JSON.stringify({ exported_at: new Date().toISOString(), dataset_id: sel.datasetId, causal_run_id: sel.causalRunId, items: rows }, null, 2)); toast("ok", "JSON exported"); };
  const exportCsv = () => { save("causyx-report.csv", "text/csv", ["kind,id,status,created,summary", ...rows.map((r) => [r.kind, r.id, r.status, r.at, r.summary].map(csvCell).join(","))].join("\n")); toast("ok", "CSV exported"); };

  return (
    <div className="page">
      <PageHead eyebrow="Records" title="Reports and History" text="Analyses, saved scenarios and simulations for the selected run. Exports are generated in your browser from what the server returns." actions={<><Button size="sm" icon={<Download size={14} />} onClick={exportCsv} disabled={!rows.length}>CSV</Button><Button size="sm" icon={<Download size={14} />} onClick={exportJson} disabled={!rows.length}>JSON</Button><Button size="sm" icon={<Printer size={14} />} onClick={() => window.print()}>Print</Button></>} />
      {!sel.causalRunId ? <EmptyState title="No analysis selected" text="Analyse a dataset first and its history will appear here." /> : data.loading && !data.data ? <CardSkeleton rows={5} /> : data.error ? <ErrorBlock error={data.error} onRetry={data.reload} /> : (
        <Card flush>
          <div className="filters" style={{ padding: 16 }}>
            <div className="search"><Search size={15} /><input className="input" style={{ paddingLeft: 34 }} placeholder="Search history" aria-label="Search history" value={q} onChange={(e) => setQ(e.target.value)} /></div>
            <Segmented value={kind} onChange={setKind} options={kinds.map((k) => ({ value: k, label: k === "all" ? "All" : kindLabel(k) }))} />
          </div>
          {rows.length ? <div className="table-wrap"><table className="t"><thead><tr><th>Type</th><th>Summary</th><th>Status</th><th>Created</th></tr></thead><tbody>
            {rows.map((r) => <tr key={r.kind + r.id}><td><Badge tone={r.kind === "analysis" ? "aqua" : "violet"}>{kindLabel(r.kind)}</Badge></td><td className="small" style={{ maxWidth: 420 }}>{r.summary}</td><td><Badge tone={r.status === "completed" || r.status === "saved" ? "ok" : ""} dot>{titleCase(r.status)}</Badge></td><td className="muted small" title={when(r.at)}>{ago(r.at)}</td></tr>)}</tbody></table></div>
            : <div style={{ padding: 24 }} className="small muted">Nothing matches. Run a simulation or optimisation and it will be listed here.</div>}
        </Card>)}
    </div>
  );
}
