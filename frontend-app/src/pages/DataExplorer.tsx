import { Database } from "lucide-react";
import { useCallback, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, CheckCircle2, FileSpreadsheet, Play, Sparkles, UploadCloud, X } from "lucide-react";
import { api } from "../api/client";
import type { DatasetSummary } from "../api/types";
import { GlowArt } from "../components/art/Glow";
import { Badge, Button, Callout, Card, CardSkeleton, EmptyState, ErrorBlock, PageHead, Stat, Tabs, useToast, cx } from "../components/ui";
import { Progress, GenerateModal } from "../components/GenerateModal";
import { BarList, PALETTE } from "../components/charts";
import { analyseDataset, type StepState } from "../lib/pipeline";
import { fmt, pct, titleCase, useAsync, when } from "../lib/hooks";
import { cleanName } from "../lib/text";
import { useSelection } from "../store/selection";

type Tab = "preview" | "variables" | "quality";

function UploadCard({ onDone }: { onDone: (d: { id: string }) => void }) {
  const toast = useToast();
  const [metrics, setMetrics] = useState<File | null>(null), [events, setEvents] = useState<File | null>(null), [name, setName] = useState("");
  const [drag, setDrag] = useState(false), [frac, setFrac] = useState(0), [phase, setPhase] = useState<"idle" | "upload" | "processing" | "ok" | "error">("idle"), [err, setErr] = useState<Error | null>(null);
  const input = useRef<HTMLInputElement>(null), evIn = useRef<HTMLInputElement>(null);
  const pick = (f: File | undefined | null) => { if (!f) return; if (!/\.csv$/i.test(f.name)) { setErr(new Error("Please choose a .csv file with a 'timestamp' column.")); setPhase("error"); return; } setErr(null); setPhase("idle"); setMetrics(f); if (!name) setName(f.name.replace(/\.csv$/i, "")); };
  const go = async () => {
    if (!metrics) return; setPhase("upload"); setFrac(0); setErr(null);
    try { const d = await api.upload(metrics, events, name, (f) => { setFrac(f); if (f >= 1) setPhase("processing"); }); setPhase("ok"); toast("ok", `Uploaded ${d.name}`); onDone(d); }
    catch (e) { setErr(e as Error); setPhase("error"); }
  };
  const busy = phase === "upload" || phase === "processing";
  return (
    <Card title="Add data" sub="Time-series CSV with a 'timestamp' column, plus an optional events CSV">
      <div className="col">
        <div className={cx("drop", drag && "over", metrics && "has")} onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files[0]); }} onClick={() => !busy && input.current?.click()} role="button" tabIndex={0} aria-label="Choose or drop a CSV file" onKeyDown={(e) => e.key === "Enter" && input.current?.click()}>
          <input ref={input} type="file" accept=".csv,text/csv" hidden onChange={(e) => pick(e.target.files?.[0])} />
          {metrics ? <><FileSpreadsheet size={26} style={{ color: "var(--blue)" }} /><b>{metrics.name}</b><span className="small muted">{(metrics.size / 1024).toFixed(1)} KB</span></>
            : <><UploadCloud size={26} style={{ color: "var(--blue)" }} /><b>Drag and drop a CSV here</b><span className="small muted">or click to browse</span></>}
        </div>
        <div className="row" style={{ alignItems: "flex-end" }}>
          <div className="grow field"><label>Dataset name</label><input className="input" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Line 3 sensors, March" maxLength={200} /></div>
          <div className="row" style={{ gap: 6 }}>
            <input ref={evIn} type="file" accept=".csv" hidden onChange={(e) => setEvents(e.target.files?.[0] ?? null)} />
            <Button size="sm" onClick={() => evIn.current?.click()}>{events ? events.name : "Add events CSV"}</Button>{events && <Button size="sm" variant="ghost" aria-label="Remove events file" onClick={() => setEvents(null)} icon={<X size={14} />} />}
          </div>
        </div>
        {(phase === "upload" || phase === "processing") && <div className="col" style={{ gap: 6 }}><div className="row between small"><span>{phase === "upload" ? "Uploading" : "Validating and cleaning on the server"}…</span><span className="num">{phase === "upload" ? Math.round(frac * 100) + "%" : ""}</span></div><div className="bar"><i style={{ width: phase === "upload" ? `${frac * 100}%` : "100%", opacity: phase === "processing" ? .6 : 1 }} /></div></div>}
        {phase === "ok" && <Callout tone="ok">Upload complete. The dataset is validated and ready to analyse.</Callout>}
        {phase === "error" && err && <Callout tone="bad"><b>Upload failed</b><div>{err.message}</div>{"issues" in err && (err as { issues: string[] }).issues.length ? <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>{(err as { issues: string[] }).issues.slice(0, 4).map((i, k) => <li key={k}>{i}</li>)}</ul> : null}</Callout>}
        <Button variant="primary" icon={<UploadCloud size={15} />} loading={busy} disabled={!metrics} onClick={go}>Upload dataset</Button>
      </div>
    </Card>
  );
}

export default function DataExplorer() {
  const sel = useSelection(), nav = useNavigate(), toast = useToast();
  const list = useAsync(() => api.datasets(), []);
  const [viewId, setViewId] = useState<string | null>(null), [tab, setTab] = useState<Tab>("preview"), [gen, setGen] = useState(false);
  const [run, setRun] = useState<{ id: string; state: StepState[] } | null>(null);
  const active = viewId ?? sel.datasetId ?? list.data?.[0]?.id ?? null;
  const detail = useAsync(() => (active ? api.dataset(active) : Promise.resolve(null)), [active]);
  const stats = useAsync(() => (active ? api.stats(active) : Promise.resolve(null)), [active]);
  const [page, setPage] = useState(0), PAGE = 12;
  const prev = useAsync(() => (active && tab === "preview" ? api.preview(active, PAGE, page * PAGE) : Promise.resolve(null)), [active, tab, page]);
  const analyse = useCallback(async (id: string) => {
    setRun({ id, state: ["idle", "idle", "idle"] });
    try { const r = await analyseDataset(id, (i, s) => setRun((o) => o && { ...o, state: o.state.map((x, k) => (k === i ? s : x)) })); sel.selectRun(r.datasetId, r.causalRunId, r.incidentId); toast("ok", "Analysis complete"); nav("/overview"); }
    catch (e) { toast("bad", (e as Error).message); setRun((o) => o && { ...o, state: o.state.map((x) => (x === "run" ? "error" : x)) }); }
  }, [sel, nav, toast]);
  const d = detail.data, q = stats.data?.quality;

  return (
    <div className="page">
      <PageHead eyebrow="Monitor" title="Data Explorer" text="Bring in sensor data, check its quality and inspect every variable before analysis."
        actions={<Button icon={<Sparkles size={15} />} onClick={() => setGen(true)}>Generate sample plant</Button>} />
      <div className="grid">
        <div className="c-4"><div className="col"><UploadCard onDone={(u) => { list.reload(); setViewId(u.id); }} />
          <Card title="Datasets" flush>
            {list.loading && !list.data ? <div style={{ padding: 20 }}><CardSkeleton rows={3} /></div> : list.error ? <div style={{ padding: 16 }}><ErrorBlock error={list.error} onRetry={list.reload} /></div>
              : !list.data?.length ? <EmptyState art={<GlowArt kind="steps" icon={Database} />} title="No datasets yet" text="Upload a CSV or generate the synthetic plant to begin." />
              : <div>{list.data.map((x: DatasetSummary) => (
                <button key={x.id} className={cx("ds-row", x.id === active && "on")} onClick={() => { setViewId(x.id); setPage(0); }}>
                  <div className="grow"><div className="row" style={{ gap: 8 }}><b className="ellipsis">{cleanName(x.name)}</b>{x.id === sel.datasetId && <Badge tone="blue">Active</Badge>}</div><div className="tiny muted">{x.n_rows.toLocaleString()} rows · {x.n_variables} vars · {x.source}</div></div>
                  <Badge tone={x.status === "ready" ? "ok" : "warn"} dot>{titleCase(x.status)}</Badge>
                </button>))}</div>}
          </Card></div></div>

        <div className="c-8">
          {!active ? <Card><EmptyState art={<GlowArt kind="rings" icon={Database} />} title="Select or add a dataset" text="Your dataset preview, quality summary and variables appear here." /></Card>
            : detail.loading && !d ? <CardSkeleton rows={7} /> : detail.error ? <ErrorBlock error={detail.error} onRetry={detail.reload} /> : d && (
              <div className="col" style={{ gap: 16 }}>
                <div className="grid">
                  <div className="c-4"><Stat label="Rows" value={d.n_rows.toLocaleString()} hint={`${d.n_variables} variables`} /></div>
                  <div className="c-4"><Stat label="Events" value={d.n_events} hint={d.has_ground_truth ? "ground truth available" : "no ground truth"} /></div>
                  <div className="c-4"><Stat label="Coverage" value={q ? pct(q.timestamp_coverage.coverage, 1) : "…"} hint={q ? (q.timestamp_coverage.regular ? "regular time grid" : "irregular time grid") : ""} tone={q && q.timestamp_coverage.coverage < 0.98 ? "warn" : "ok"} /></div>
                </div>
                <Card title={cleanName(d.name)} sub={`${when(d.start)} to ${when(d.end)} · step ${d.step_seconds}s`} actions={<Button variant="primary" size="sm" icon={<Play size={14} />} loading={!!run && run.state.some((s) => s === "run")} onClick={() => analyse(d.id)}>Analyse this dataset</Button>}>
                  {run && run.id === d.id && <div style={{ marginBottom: 16 }}><Progress steps={["Detect anomalies", "Discover causal graph", "Rank root causes"]} state={run.state} /></div>}
                  <Tabs value={tab} onChange={(t) => { setTab(t); setPage(0); }} tabs={[{ value: "preview", label: "Preview" }, { value: "variables", label: "Variables" }, { value: "quality", label: "Data quality" }]} />
                  <div style={{ marginTop: 14 }}>
                    {tab === "preview" && (prev.loading && !prev.data ? <CardSkeleton rows={4} /> : prev.error ? <ErrorBlock error={prev.error} onRetry={prev.reload} /> : prev.data && <>
                      <div className="table-wrap"><table className="t compact"><thead><tr>{prev.data.columns.map((c) => <th key={c}>{c.replace(/_/g, " ")}</th>)}</tr></thead>
                        <tbody>{prev.data.rows.map((r, i) => <tr key={i}>{r.map((v, k) => <td key={k} className="num mono" style={{ whiteSpace: "nowrap" }}>{v == null || v === "" ? <span className="miss">missing</span> : typeof v === "number" ? fmt(v, 3) : String(v).replace("T", " ")}</td>)}</tr>)}</tbody></table></div>
                      <div className="row between" style={{ marginTop: 12 }}><span className="small muted">Rows {prev.data.offset + 1} to {Math.min(prev.data.offset + PAGE, prev.data.total_rows)} of {prev.data.total_rows.toLocaleString()} (raw file)</span>
                        <div className="row"><Button size="sm" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</Button><Button size="sm" disabled={(page + 1) * PAGE >= prev.data.total_rows} onClick={() => setPage(page + 1)}>Next</Button></div></div></>)}
                    {tab === "variables" && (stats.loading && !stats.data ? <CardSkeleton rows={5} /> : <div className="table-wrap"><table className="t"><thead><tr><th>Variable</th><th>Role</th><th className="r">Mean</th><th className="r">Std</th><th className="r">Min</th><th className="r">Max</th><th className="r">Missing</th></tr></thead>
                      <tbody>{d.variables.map((v) => { const s = stats.data?.variables[v.name]; return <tr key={v.name}><td><b>{titleCase(v.name)}</b><div className="tiny muted mono">{v.name} · {v.unit}</div></td><td><Badge tone={v.role === "controllable" ? "blue" : v.role === "kpi" ? "violet" : ""}>{titleCase(v.role)}</Badge></td>
                        <td className="r num">{fmt(s?.mean)}</td><td className="r num">{fmt(s?.std)}</td><td className="r num">{fmt(s?.min)}</td><td className="r num">{fmt(s?.max)}</td><td className="r num">{s ? s.missing : "n/a"}</td></tr>; })}</tbody></table></div>)}
                    {tab === "quality" && (stats.loading && !q ? <CardSkeleton rows={5} /> : q && (
                      <div className="col" style={{ gap: 18 }}>
                        <div className="grid" style={{ gap: 12 }}>
                          {[["Raw rows", q.raw_rows.toLocaleString(), ""], ["After cleaning", q.total_observations.toLocaleString(), ""], ["Duplicates removed", q.duplicate_records, q.duplicate_records ? "warn" : "ok"], ["Missing (raw)", q.missing_values_total_raw, q.missing_values_total_raw ? "warn" : "ok"]].map(([l, v, t]) => <div key={String(l)} className="c-3"><div className="mini"><div className="tiny muted">{l}</div><div className={cx("mini-v num", t as string)}>{v}</div></div></div>)}
                        </div>
                        <div><h3 style={{ marginBottom: 10 }}>Missing values by variable <span className="muted small" style={{ fontWeight: 400 }}>(raw file)</span></h3>
                          <BarList color={PALETTE.warn} items={Object.entries(q.missing_values_raw).sort((a, b) => b[1] - a[1]).map(([k, v]) => ({ label: titleCase(k), value: v }))} /></div>
                        {Object.keys(q.missing_values_after_cleaning).length > 0 && <Callout tone="warn">Still missing after cleaning: {Object.entries(q.missing_values_after_cleaning).map(([k, v]) => `${titleCase(k)} (${v})`).join(", ")}.</Callout>}
                        {q.validation_warnings.length > 0 ? q.validation_warnings.map((w, i) => <Callout key={i} tone="warn"><AlertTriangle size={0} />{w}</Callout>) : <Callout tone="ok"><CheckCircle2 size={0} />No validation warnings.</Callout>}
                      </div>))}
                  </div>
                </Card>
              </div>)}
        </div>
      </div>
      <GenerateModal open={gen} onClose={() => { setGen(false); list.reload(); }} />
    </div>
  );
}
