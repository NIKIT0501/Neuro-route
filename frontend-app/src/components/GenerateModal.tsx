import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Check, Loader2, Sparkles } from "lucide-react";
import { Button, Field, Modal, useToast } from "./ui";
import { generateAndAnalyse, type StepState } from "../lib/pipeline";
import { useSelection } from "../store/selection";

const STEPS = ["Generate synthetic plant data", "Detect anomalies", "Discover causal graph", "Rank root causes"];
export function Progress({ steps, state }: { steps: string[]; state: StepState[] }) {
  return <div className="col" style={{ gap: 10 }}>{steps.map((s, i) => (
    <div key={s} className="row" style={{ gap: 10, color: state[i] === "idle" ? "var(--text-3)" : "var(--text)" }}>
      <span className="prog-dot" data-s={state[i]}>{state[i] === "done" ? <Check size={12} /> : state[i] === "run" ? <Loader2 size={12} className="spin" /> : null}</span>{s}</div>
  ))}</div>;
}

export function GenerateModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const sel = useSelection(), nav = useNavigate(), toast = useToast();
  const [name, setName] = useState("Synthetic plant"), [seed, setSeed] = useState("11"), [steps, setSteps] = useState("6000");
  const [state, setState] = useState<StepState[]>(STEPS.map(() => "idle")), [busy, setBusy] = useState(false);
  const seedN = Number(seed), stepsN = Number(steps);
  const errs = { name: name.trim() ? null : "Give the dataset a name", seed: Number.isInteger(seedN) && seedN >= 0 ? null : "Whole number, 0 or more", steps: Number.isInteger(stepsN) && stepsN >= 2000 && stepsN <= 200000 ? null : "Between 2,000 and 200,000" };
  const valid = !errs.name && !errs.seed && !errs.steps;
  const run = async () => {
    setBusy(true); setState(STEPS.map(() => "idle"));
    try {
      const r = await generateAndAnalyse({ name: name.trim(), seed: seedN, n_steps: stepsN }, (i, s) => setState((o) => o.map((x, k) => (k === i ? s : x))));
      sel.selectRun(r.datasetId, r.causalRunId, r.incidentId); toast("ok", "Analysis ready"); onClose(); nav("/overview");
    } catch (e) { toast("bad", (e as Error).message); setState((o) => o.map((x) => (x === "run" ? "error" : x))); }
    finally { setBusy(false); }
  };
  return (
    <Modal open={open} onClose={busy ? () => {} : onClose} title="Generate sample plant" footer={<><Button onClick={onClose} disabled={busy}>Cancel</Button><Button variant="primary" icon={<Sparkles size={15} />} loading={busy} disabled={!valid} onClick={run}>Generate and analyse</Button></>}>
      <div className="col">
        <p className="muted small">Creates a reproducible synthetic plant with injected faults, then runs the full analysis. Takes under a minute.</p>
        <Field label="Dataset name" error={errs.name}><input className={"input" + (errs.name ? " invalid" : "")} value={name} onChange={(e) => setName(e.target.value)} maxLength={80} /></Field>
        <div className="row" style={{ alignItems: "flex-start" }}>
          <div className="grow"><Field label="Random seed" error={errs.seed}><input className={"input" + (errs.seed ? " invalid" : "")} inputMode="numeric" value={seed} onChange={(e) => setSeed(e.target.value)} /></Field></div>
          <div className="grow"><Field label="Time steps" error={errs.steps} hint="1 step = 1 minute"><input className={"input" + (errs.steps ? " invalid" : "")} inputMode="numeric" value={steps} onChange={(e) => setSteps(e.target.value)} /></Field></div>
        </div>
        {busy || state.some((s) => s !== "idle") ? <Progress steps={STEPS} state={state} /> : null}
      </div>
    </Modal>
  );
}
