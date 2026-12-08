import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { ArrowLeft, FolderOpen, LineChart, ShieldCheck } from "lucide-react";
import { Logo } from "../components/art";
import { RingsArt } from "../components/art/Rings";
import { Button, Field, Segmented } from "../components/ui";
import { useAuth } from "../store/auth";
import "../styles/warm.css";
import "./login.css";

export default function Login() {
  const { user, signIn, signUp, guest } = useAuth(), nav = useNavigate();
  const [mode, setMode] = useState<"in" | "up">("in");
  const [f, setF] = useState({ name: "", email: "", role: "", pass: "" });
  const [err, setErr] = useState<string | null>(null), [busy, setBusy] = useState(false), [touched, setTouched] = useState(false);
  if (user) return <Navigate to={user.startPage === "projects" ? "/projects" : "/overview"} replace />;

  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });
  const errs = {
    name: mode === "up" && !f.name.trim() ? "Tell us what to call you" : null,
    email: !/^\S+@\S+\.\S+$/.test(f.email.trim()) ? "Enter a valid email address" : null,
    pass: f.pass.length < (mode === "up" ? 6 : 1) ? (mode === "up" ? "Use at least 6 characters" : "Enter your passcode") : null,
  };
  const invalid = !!(errs.name || errs.email || errs.pass);
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setTouched(true); setErr(null); if (invalid) return;
    setBusy(true);
    const m = mode === "up" ? await signUp(f) : await signIn(f.email, f.pass);
    setBusy(false); if (m) setErr(m); else nav("/overview");
  };

  return (
    <div className="login warm">
      <div className="lg-panel">
        <Link to="/" className="lg-back"><ArrowLeft size={14} />Back to home</Link>
        <div className="lg-card">
          <span className="w-brand"><Logo size={40} /><span><b>Causyx</b></span></span>
          <h1>{mode === "in" ? "Welcome back" : "Create your profile"}</h1>
          <p className="muted">{mode === "in" ? "Sign in to reopen your saved projects." : "Save your projects and pick up where you left off."}</p>
          <Segmented value={mode} onChange={(m) => { setMode(m); setErr(null); setTouched(false); }} options={[{ value: "in", label: "Sign in" }, { value: "up", label: "Create account" }]} />
          <form onSubmit={submit} noValidate className="col" style={{ gap: 14 }}>
            {mode === "up" && <Field label="Your name" error={touched ? errs.name : null}><input className="input" autoComplete="name" value={f.name} onChange={set("name")} /></Field>}
            <Field label="Email" error={touched ? errs.email : null}><input className="input" type="email" autoComplete="email" value={f.email} onChange={set("email")} /></Field>
            {mode === "up" && <Field label="Role or team (optional)"><input className="input" value={f.role} onChange={set("role")} placeholder="e.g. Plant reliability" /></Field>}
            <Field label="Passcode" error={touched ? errs.pass : null}><input className="input" type="password" autoComplete={mode === "up" ? "new-password" : "current-password"} value={f.pass} onChange={set("pass")} /></Field>
            {err && <div role="alert" className="lg-err">{err}</div>}
            <Button variant="primary" size="lg" type="submit" loading={busy}>{mode === "in" ? "Sign in" : "Create account"}</Button>
          </form>
          <div className="lg-or"><span>or</span></div>
          <Button size="lg" onClick={() => { guest(); nav("/overview"); }}>Continue as guest</Button>
          <p className="tiny muted lg-note">Profiles are stored on this device only. They keep your projects organised and are not a secure login.</p>
        </div>
      </div>
      <aside className="lg-art" aria-hidden>
        <RingsArt className="lg-rings" />
        <div className="lg-pitch"><h2>Pick up exactly where you left off</h2>
          <ul><li><FolderOpen size={16} />Every analysis is saved as a project</li><li><LineChart size={16} />Reopen results, simulations and reports</li><li><ShieldCheck size={16} />Stays on your machine</li></ul></div>
      </aside>
    </div>
  );
}
