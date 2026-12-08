import { useState } from "react";
import { RotateCcw, Server } from "lucide-react";
import { apiBase, clearCache } from "../api/client";
import { Accordion, Badge, Button, Card, Callout, Field, PageHead, Segmented, useToast } from "../components/ui";
import { useAuth } from "../store/auth";
import { useSelection } from "../store/selection";
import { useHealth } from "../lib/hooks";

export default function Settings() {
  const { user, update } = useAuth(), sel = useSelection(), toast = useToast(), health = useHealth();
  const [name, setName] = useState(user?.name ?? ""), [role, setRole] = useState(user?.role ?? ""), [url, setUrl] = useState(sel.apiBase);
  const urlOk = !url || /^https?:\/\/[^\s/]+/i.test(url);
  const dirty = name.trim() !== user?.name || role.trim() !== user?.role;
  return (
    <div className="page">
      <PageHead eyebrow="Workspace" title="Settings" text="Your profile and preferences." />
      <div className="grid">
        <div className="c-6"><Card title="Profile" sub={user?.guest ? "You are using a guest profile" : user?.email}>
          <div className="col" style={{ gap: 14 }}>
            <Field label="Name"><input className="input" value={name} maxLength={60} onChange={(e) => setName(e.target.value)} /></Field>
            <Field label="Role or team"><input className="input" value={role} maxLength={60} onChange={(e) => setRole(e.target.value)} placeholder="e.g. Plant reliability" /></Field>
            <Field label="Open after sign-in"><Segmented value={user?.startPage ?? "overview"} onChange={(v) => update({ startPage: v })} options={[{ value: "overview", label: "Overview" }, { value: "projects", label: "My projects" }]} /></Field>
            <div className="row"><Button variant="primary" disabled={!dirty || !name.trim()} onClick={() => { update({ name: name.trim(), role: role.trim() }); toast("ok", "Profile saved"); }}>Save profile</Button></div>
            {user?.guest && <Callout tone="">Create an account from the sign-in page to keep your projects under your own name.</Callout>}
          </div></Card></div>
        <div className="c-6"><div className="col" style={{ gap: 16 }}>
          <Card title="Current project" sub="Close it to start fresh. Your saved projects are kept.">
            <div className="row"><Button icon={<RotateCcw size={14} />} disabled={!sel.causalRunId} onClick={() => { sel.reset(); toast("ok", "Project closed"); }}>Close current project</Button></div></Card>
          <Card title="About"><div className="col small" style={{ gap: 8 }}><b>Causyx: Discover. Diagnose. Intervene.</b><span className="muted">Results are model estimates. Review them with your engineers before acting.</span></div></Card>
          <Accordion title="Advanced: server connection">
            <div className="col" style={{ gap: 12 }}>
              <div className="row between"><span className="small muted">Status</span>{health.ok === null ? <Badge dot>Checking</Badge> : health.ok ? <Badge tone="ok" dot>Connected</Badge> : <Badge tone="bad" dot>Not reachable</Badge>}</div>
              <Field label="Server address" error={urlOk ? null : "Enter a full address such as http://127.0.0.1:8000"} hint={`Leave empty to use this server (${apiBase()}).`}><input className="input" value={url} onChange={(e) => setUrl(e.target.value)} /></Field>
              <div className="row"><Button icon={<Server size={15} />} disabled={!urlOk} onClick={() => { sel.set({ apiBase: url.trim().replace(/\/+$/, "") }); clearCache(); toast("ok", "Saved"); setTimeout(() => window.location.reload(), 400); }}>Save and reload</Button></div>
            </div>
          </Accordion>
        </div></div>
      </div>
    </div>
  );
}
