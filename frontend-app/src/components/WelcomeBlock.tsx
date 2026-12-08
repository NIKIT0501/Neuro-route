import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, FlaskConical, FolderOpen, Sparkles, Star } from "lucide-react";
import { Button } from "./ui";
import { useAuth } from "../store/auth";
import { useProjects } from "../store/projects";
import { useSelection } from "../store/selection";
import { ago } from "../lib/hooks";
import "./welcome.css";

const greet = () => { const h = new Date().getHours(); return h < 5 ? "Working late" : h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening"; };

/** Personal header for the overview: greeting, the project to continue, and pinned projects. */
export function WelcomeBlock({ onNew }: { onNew: () => void }) {
  const { user } = useAuth(), { projects, upsert } = useProjects(), sel = useSelection(), nav = useNavigate();
  const recent = [...projects].sort((a, b) => +new Date(b.openedAt) - +new Date(a.openedAt));
  const current = projects.find((p) => p.runId === sel.causalRunId) ?? recent[0];
  const pinned = projects.filter((p) => p.pinned && p.id !== current?.id).slice(0, 3);
  const open = (p: (typeof projects)[number]) => { sel.selectRun(p.datasetId, p.runId, null); upsert({ name: p.name, datasetId: p.datasetId, runId: p.runId }); };
  const first = user && !user.guest ? user.name.split(" ")[0] : "";
  return (
    <section className="welcome" aria-label="Welcome">
      <div className="wb-main">
        <div className="eyebrow">Overview</div>
        <h1>{greet()}{first ? `, ${first}` : ""}</h1>
        <p className="muted">What is failing, why it is happening, and the smallest safe fix.</p>
        <div className="row wrap" style={{ marginTop: 14 }}>
          <Button icon={<Sparkles size={15} />} onClick={onNew}>New sample analysis</Button>
          <Link to="/simulation"><Button variant="primary" icon={<FlaskConical size={15} />}>Open Simulation Studio</Button></Link>
        </div>
      </div>
      <div className="wb-side">
        <div className="tiny wb-label">{current ? (current.runId === sel.causalRunId ? "Working on" : "Continue where you left off") : "Your projects"}</div>
        {current ? (
          <button className="wb-proj" onClick={() => { if (current.runId !== sel.causalRunId) open(current); nav("/overview"); }}>
            <span className="proj-ico"><FolderOpen size={17} /></span><span className="grow"><b className="ellipsis">{current.name}</b><span className="tiny muted">Opened {ago(current.openedAt)}</span></span><ArrowRight size={15} />
          </button>
        ) : <p className="small muted">Run your first analysis and it will be saved here automatically.</p>}
        {pinned.map((p) => <button key={p.id} className="wb-proj sm" onClick={() => { open(p); }}><Star size={14} fill="var(--warn)" color="var(--warn)" /><span className="ellipsis grow">{p.name}</span></button>)}
        <Link to="/projects" className="small wb-all">All projects <ArrowRight size={13} /></Link>
      </div>
    </section>
  );
}
