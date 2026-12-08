import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { FolderOpen, Plus, Search, Star, Trash2, Pencil, Download, Database } from "lucide-react";
import { api } from "../api/client";
import { Badge, Button, Card, CardSkeleton, EmptyState, ErrorBlock, Field, Modal, PageHead, Segmented, useToast } from "../components/ui";
import { useSelection } from "../store/selection";
import { useProjects, type Project } from "../store/projects";
import { useAuth } from "../store/auth";
import { ago, useAsync } from "../lib/hooks";
import { cleanName } from "../lib/text";

export default function Projects() {
  const { user } = useAuth(), { projects, upsert, patch, remove } = useProjects(), sel = useSelection(), nav = useNavigate(), toast = useToast();
  const [q, setQ] = useState(""), [view, setView] = useState<"all" | "pinned">("all"), [sort, setSort] = useState<"recent" | "name">("recent");
  const [edit, setEdit] = useState<Project | null>(null), [del, setDel] = useState<Project | null>(null);
  const [name, setName] = useState(""), [note, setNote] = useState("");

  /* what exists on the server, so earlier work can be found and a missing dataset can be flagged */
  const server = useAsync(async () => {
    const ds = await api.datasets();
    const runs = await Promise.all(ds.map(async (d) => ({ d, runs: await api.causalRuns(d.id).catch(() => []) })));
    return runs;
  }, [projects.length]);
  const known = new Set(projects.map((p) => p.runId));
  const found = (server.data ?? []).flatMap(({ d, runs }) => runs.filter((r) => !known.has(r.run_id)).slice(0, 1).map((r) => ({ d, r })));
  const byDs = new Map((server.data ?? []).map(({ d }) => [d.id, d]));
  const liveRuns = new Set((server.data ?? []).flatMap(({ runs }) => runs.map((r) => r.run_id)));

  const list = useMemo(() => projects
    .filter((p) => (view === "all" || p.pinned) && (!q || (p.name + p.note).toLowerCase().includes(q.toLowerCase())))
    .sort((a, b) => (a.pinned === b.pinned ? 0 : a.pinned ? -1 : 1) || (sort === "name" ? a.name.localeCompare(b.name) : +new Date(b.openedAt) - +new Date(a.openedAt))), [projects, q, view, sort]);

  const open = (p: Project) => { sel.selectRun(p.datasetId, p.runId, null); upsert({ name: p.name, datasetId: p.datasetId, runId: p.runId }); nav("/overview"); };
  const addFound = () => { found.forEach(({ d, r }) => upsert({ name: cleanName(d.name), datasetId: d.id, runId: r.run_id })); toast("ok", `Added ${found.length} earlier project${found.length === 1 ? "" : "s"}`); };

  return (
    <div className="page">
      <PageHead eyebrow="Workspace" title={`${user?.guest ? "Your" : (user?.name.split(" ")[0] ?? "Your") + "’s"} projects`} text="Every analysis you run is saved here automatically. Reopen one any time to pick up where you left off." actions={<Button variant="primary" icon={<Plus size={15} />} onClick={() => nav("/data")}>New project</Button>} />
      <div className="col" style={{ gap: 16 }}>
        {found.length > 0 && <Card><div className="row between wrap"><div className="row" style={{ gap: 12 }}><Download size={18} style={{ color: "var(--blue)" }} /><div><b>{found.length} earlier analys{found.length === 1 ? "is" : "es"} found</b><div className="small muted">{found.map(({ d }) => cleanName(d.name)).slice(0, 3).join(", ")}{found.length > 3 ? " and more" : ""} are on this server but not in your list yet.</div></div></div><Button onClick={addFound}>Add to my projects</Button></div></Card>}
        <div className="filters">
          <div className="search"><Search size={15} /><input className="input" style={{ paddingLeft: 34 }} aria-label="Search projects" placeholder="Search projects" value={q} onChange={(e) => setQ(e.target.value)} /></div>
          <Segmented value={view} onChange={setView} options={[{ value: "all", label: "All" }, { value: "pinned", label: "Pinned" }]} />
          <Segmented value={sort} onChange={setSort} options={[{ value: "recent", label: "Recent" }, { value: "name", label: "Name" }]} />
        </div>
        {server.loading && !server.data && !projects.length ? <CardSkeleton rows={3} /> : server.error && !projects.length ? <ErrorBlock error={server.error} onRetry={server.reload} />
          : !list.length ? <Card><EmptyState title={projects.length ? "No projects match" : "No projects yet"} text={projects.length ? "Try a different search or filter." : "Generate a sample plant or upload your own data. It will appear here automatically."} action={!projects.length ? <Button variant="primary" icon={<Database size={15} />} onClick={() => nav("/data")}>Start a project</Button> : undefined} /></Card>
          : <div className="proj-grid">{list.map((p) => { const d = byDs.get(p.datasetId); const gone = !!server.data && !liveRuns.has(p.runId); const active = sel.causalRunId === p.runId;
            return (
              <Card key={p.id} hover className="proj">
                <div className="row between"><span className="proj-ico"><FolderOpen size={18} /></span><div className="row" style={{ gap: 2 }}>
                  <button className="icon-btn" aria-label={p.pinned ? "Unpin" : "Pin"} aria-pressed={p.pinned} onClick={() => patch(p.id, { pinned: !p.pinned })}><Star size={16} fill={p.pinned ? "var(--warn)" : "none"} color={p.pinned ? "var(--warn)" : undefined} /></button>
                  <button className="icon-btn" aria-label="Rename or add a note" onClick={() => { setEdit(p); setName(p.name); setNote(p.note); }}><Pencil size={15} /></button>
                  <button className="icon-btn" aria-label="Remove from my projects" onClick={() => setDel(p)}><Trash2 size={15} /></button></div></div>
                <h3 className="ellipsis" title={p.name}>{p.name}</h3>
                <div className="small muted">{d ? `${d.n_rows.toLocaleString()} readings · ${d.n_variables} variables` : gone ? "Data not found on the server" : " "}</div>
                {p.note && <p className="small proj-note">{p.note}</p>}
                <div className="row between" style={{ marginTop: "auto", paddingTop: 12 }}><span className="tiny muted">Opened {ago(p.openedAt)}</span>{active ? <Badge tone="ok" dot>Open now</Badge> : gone ? <Badge tone="warn">Unavailable</Badge> : null}</div>
                <Button variant={active ? undefined : "primary"} size="sm" disabled={gone} onClick={() => open(p)}>{active ? "Continue" : "Open project"}</Button>
              </Card>); })}</div>}
      </div>

      <Modal open={!!edit} onClose={() => setEdit(null)} title="Project details" footer={<><Button onClick={() => setEdit(null)}>Cancel</Button><Button variant="primary" disabled={!name.trim()} onClick={() => { if (edit) patch(edit.id, { name: name.trim(), note: note.trim() }); setEdit(null); toast("ok", "Project updated"); }}>Save</Button></>}>
        <div className="col" style={{ gap: 14 }}><Field label="Name"><input className="input" value={name} maxLength={80} onChange={(e) => setName(e.target.value)} /></Field><Field label="Note (optional)"><input className="input" value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} placeholder="What is this analysis for?" /></Field></div>
      </Modal>
      <Modal open={!!del} onClose={() => setDel(null)} title="Remove from my projects?" footer={<><Button onClick={() => setDel(null)}>Keep it</Button><Button variant="primary" onClick={() => { if (del) { remove(del.id); if (sel.causalRunId === del.runId) sel.reset(); } setDel(null); toast("ok", "Removed from your list"); }}>Remove</Button></>}>
        <p className="muted">This only removes it from your list. The data and results stay on the server, and you can add it back later.</p>
      </Modal>
    </div>
  );
}
