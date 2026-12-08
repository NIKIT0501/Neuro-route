import { useEffect, useMemo, useRef, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate, Link } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { Activity, Bell, ChevronsLeft, ChevronsRight, Database, FileText, FlaskConical, GitBranch, LayoutDashboard, Lightbulb, Menu, Network, Search, Settings as Cog, Sparkles, X, FolderOpen, LogOut, Star } from "lucide-react";
import { Logo } from "../components/art";
import { Badge, Button, cx } from "../components/ui";
import { api } from "../api/client";
import { useSelection } from "../store/selection";
import { useAuth } from "../store/auth";
import { useProjects } from "../store/projects";
import { useAsync, useHealth, titleCase, when } from "../lib/hooks";
import { cleanName } from "../lib/text";
import { GenerateModal } from "../components/GenerateModal";
import "./shell.css";

export const NAV = [
  { to: "/projects", label: "My Projects", icon: FolderOpen, group: "Workspace" },
  { to: "/overview", label: "Overview", icon: LayoutDashboard, group: "Monitor" },
  { to: "/data", label: "Data Explorer", icon: Database, group: "Monitor" },
  { to: "/monitoring", label: "Predictive Monitoring", icon: Activity, group: "Monitor" },
  { to: "/causal", label: "Causal Discovery", icon: Network, group: "Analyse" },
  { to: "/root-cause", label: "Root Cause Analysis", icon: GitBranch, group: "Analyse" },
  { to: "/simulation", label: "Simulation Studio", icon: FlaskConical, group: "Act" },
  { to: "/interventions", label: "Interventions", icon: Lightbulb, group: "Act" },
  { to: "/reports", label: "Reports", icon: FileText, group: "Act" },
  { to: "/settings", label: "Settings", icon: Cog, group: "System" },
] as const;

function Sidebar({ collapsed, setCollapsed, mobileOpen, closeMobile }: { collapsed: boolean; setCollapsed: (v: boolean) => void; mobileOpen: boolean; closeMobile: () => void }) {
  const groups = [...new Set(NAV.map((n) => n.group))];
  return (
    <>
      {mobileOpen && <div className="nav-scrim" onClick={closeMobile} />}
      <aside className={cx("sidebar", collapsed && "collapsed", mobileOpen && "open")} aria-label="Primary">
        <Link to="/" className="brand" onClick={closeMobile}><Logo size={30} /><span className="brand-name"><b>Causyx</b></span></Link>
        <nav>{groups.map((g) => (
          <div key={g} className="nav-group"><div className="nav-title">{g}</div>
            {NAV.filter((n) => n.group === g).map((n) => (
              <NavLink key={n.to} to={n.to} onClick={closeMobile} className={({ isActive }) => cx("nav-item", isActive && "active")} title={collapsed ? n.label : undefined}>
                <n.icon size={18} /><span>{n.label}</span>
              </NavLink>
            ))}
          </div>
        ))}</nav>
        <div className="side-foot">
          <div className="tagline"><Sparkles size={14} /><span>Discover. Diagnose. Intervene.</span></div>
          <button className="nav-item collapse-btn" onClick={() => setCollapsed(!collapsed)} aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}>{collapsed ? <ChevronsRight size={18} /> : <ChevronsLeft size={18} />}<span>Collapse</span></button>
        </div>
      </aside>
    </>
  );
}

/** Keeps the saved-project list in step with whichever analysis is open. */
function ProjectSync() {
  const sel = useSelection(), { upsert } = useProjects();
  useEffect(() => {
    if (!sel.datasetId || !sel.causalRunId) return;
    let live = true; const run = sel.causalRunId, ds = sel.datasetId;
    api.dataset(ds).then((d) => { if (live) upsert({ name: cleanName(d.name), datasetId: ds, runId: run }); }).catch(() => undefined);
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sel.datasetId, sel.causalRunId]);
  return null;
}

function UserMenu() {
  const { user, signOut } = useAuth(), sel = useSelection(), nav = useNavigate();
  const [open, setOpen] = useState(false), ref = useRef<HTMLDivElement>(null);
  useEffect(() => { const h = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); }; document.addEventListener("mousedown", h); return () => document.removeEventListener("mousedown", h); }, []);
  if (!user) return null;
  const initials = (user.name || "?").split(/\s+/).map((w) => w[0]).join("").slice(0, 2).toUpperCase();
  return (
    <div className="user-menu" ref={ref}>
      <button className="avatar" aria-haspopup="menu" aria-expanded={open} aria-label="Account menu" onClick={() => setOpen(!open)}>{initials}</button>
      {open && <div className="um-pop" role="menu">
        <div className="um-head"><b>{user.name}</b><span className="tiny muted">{user.guest ? "Guest profile" : user.email}</span>{user.role && <span className="tiny muted">{user.role}</span>}</div>
        <button role="menuitem" onClick={() => { setOpen(false); nav("/projects"); }}><FolderOpen size={15} />My projects</button>
        <button role="menuitem" onClick={() => { setOpen(false); nav("/settings"); }}><Cog size={15} />Settings</button>
        <button role="menuitem" onClick={() => { signOut(); sel.reset(); nav("/"); }}><LogOut size={15} />Sign out</button>
      </div>}
    </div>
  );
}

function SearchBox() {
  const [open, setOpen] = useState(false), [q, setQ] = useState(""), nav = useNavigate(), sel = useSelection(), inputRef = useRef<HTMLInputElement>(null);
  const dash = useAsync(() => (sel.causalRunId ? api.dashboard(sel.causalRunId, sel.incidentId) : Promise.resolve(null)), [sel.causalRunId]);
  useEffect(() => { const k = (e: KeyboardEvent) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setOpen(true); } if (e.key === "Escape") setOpen(false); }; window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k); }, []);
  useEffect(() => { if (open) { setQ(""); setTimeout(() => inputRef.current?.focus(), 30); } }, [open]);
  const items = useMemo(() => {
    const out: { label: string; hint: string; to: string; onPick?: () => void }[] = NAV.map((n) => ({ label: n.label, hint: "Page", to: n.to }));
    dash.data?.causal_graph.nodes.forEach((n) => out.push({ label: n.label, hint: `Variable · ${n.id}`, to: "/causal" }));
    dash.data?.overview.incidents.forEach((i) => out.push({ label: `${titleCase(i.id)} · ${i.kind}`, hint: `Incident · ${i.max_severity}`, to: "/root-cause", onPick: () => sel.set({ incidentId: i.id }) }));
    const s = q.trim().toLowerCase(); return (s ? out.filter((o) => (o.label + o.hint).toLowerCase().includes(s)) : out.slice(0, 9)).slice(0, 9);
  }, [q, dash.data, sel]);
  return (
    <>
      <button className="search-btn" onClick={() => setOpen(true)} aria-label="Search"><Search size={15} /><span>Search pages, variables, incidents</span><kbd>Ctrl K</kbd></button>
      <AnimatePresence>{open && (
        <motion.div className="scrim top" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onMouseDown={() => setOpen(false)}>
          <motion.div className="palette card" initial={{ y: -10, opacity: 0 }} animate={{ y: 0, opacity: 1 }} exit={{ y: -6, opacity: 0 }} onMouseDown={(e) => e.stopPropagation()} role="dialog" aria-label="Search">
            <div className="palette-in"><Search size={16} className="muted" /><input ref={inputRef} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Type to search…" aria-label="Search query" onKeyDown={(e) => { if (e.key === "Enter" && items[0]) { items[0].onPick?.(); nav(items[0].to); setOpen(false); } }} /></div>
            <div className="palette-list">{items.length ? items.map((o, i) => <button key={i} className="palette-row" onClick={() => { o.onPick?.(); nav(o.to); setOpen(false); }}><span>{o.label}</span><span className="muted tiny">{o.hint}</span></button>) : <div className="muted small" style={{ padding: 16 }}>No matches.</div>}</div>
          </motion.div>
        </motion.div>
      )}</AnimatePresence>
    </>
  );
}

function Notifications() {
  const [open, setOpen] = useState(false), sel = useSelection();
  const dash = useAsync(() => (sel.causalRunId ? api.dashboard(sel.causalRunId, sel.incidentId) : Promise.resolve(null)), [sel.causalRunId]);
  const items = useMemo(() => {
    const d = dash.data; if (!d) return [] as { id: string; tone: "bad" | "warn" | "blue"; title: string; text: string }[];
    const out: { id: string; tone: "bad" | "warn" | "blue"; title: string; text: string }[] = [];
    d.overview.incidents.slice(0, 3).forEach((i) => out.push({ id: i.id, tone: i.max_severity === "CRITICAL" || i.max_severity === "HIGH" ? "bad" : "warn", title: `${titleCase(i.id)} · ${i.max_severity.toLowerCase()}`, text: `${when(i.start)} · ${i.anomalous_variables.length} variable(s) affected` }));
    d.explanation.sensor_warnings.slice(0, 2).forEach((w, k) => out.push({ id: "w" + k, tone: "warn", title: "Sensor warning", text: w }));
    return out;
  }, [dash.data]);
  return (
    <div className="pop-wrap">
      <button className="icon-btn" aria-label="Notifications" aria-expanded={open} onClick={() => setOpen(!open)}><Bell size={17} />{items.length > 0 && <i className="notif-dot" />}</button>
      <AnimatePresence>{open && (<>
        <div className="pop-scrim" onClick={() => setOpen(false)} />
        <motion.div className="pop card" initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
          <div className="pop-head"><b>Notifications</b><span className="tiny muted">from the current analysis</span></div>
          {items.length ? items.map((n) => <div key={n.id} className="pop-row"><Badge tone={n.tone} dot>{n.title}</Badge><div className="small muted" style={{ marginTop: 4 }}>{n.text}</div></div>) : <div className="small muted" style={{ padding: 16 }}>Nothing to report. Notifications come from detected incidents and sensor warnings in the selected analysis.</div>}
        </motion.div></>
      )}</AnimatePresence>
    </div>
  );
}

function crumbs(path: string) { const n = NAV.find((x) => path.startsWith(x.to)); return n ? [n.group, n.label] : ["Causyx"]; }

export function Shell() {
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem("nr.collapsed") === "1");
  const [mobile, setMobile] = useState(false), [gen, setGen] = useState(false);
  const loc = useLocation(), sel = useSelection(), health = useHealth();
  useEffect(() => { localStorage.setItem("nr.collapsed", collapsed ? "1" : "0"); }, [collapsed]);
  useEffect(() => setMobile(false), [loc.pathname]);
  const ds = useAsync(() => (sel.datasetId ? api.dataset(sel.datasetId) : Promise.resolve(null)), [sel.datasetId]);
  const [grp, page] = crumbs(loc.pathname);
  return (
    <div className={cx("app", collapsed && "collapsed")}>
      <Sidebar collapsed={collapsed} setCollapsed={setCollapsed} mobileOpen={mobile} closeMobile={() => setMobile(false)} />
      <div className="main">
        <header className="topbar">
          <button className="icon-btn menu-btn" aria-label="Open navigation" onClick={() => setMobile(!mobile)}>{mobile ? <X size={18} /> : <Menu size={18} />}</button>
          <div className="crumbs"><span className="muted">{grp}</span><span className="muted">/</span><b>{page}</b></div>
          <div className="grow" />
          <SearchBox />
          <Link to="/data" className="ctx" title="Active dataset and run">
            <span className={cx("hdot", health.ok === false && "bad")} /><span className="ctx-name">{ds.data ? cleanName(ds.data.name) : "No project"}</span>
          </Link>
          <Notifications />
          <UserMenu />
        </header>
        <main className="content" id="main">
          <AnimatePresence mode="wait"><motion.div key={loc.pathname} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: .18 }}><Outlet context={{ openGenerate: () => setGen(true) }} /></motion.div></AnimatePresence>
        </main>
      </div>
      <GenerateModal open={gen} onClose={() => setGen(false)} />
      <ProjectSync />
      {health.ok === false && <div className="offline"><Button size="sm" onClick={() => location.reload()}>Retry</Button> Cannot reach the Causyx server. Make sure it is running, then retry.</div>}
    </div>
  );
}
