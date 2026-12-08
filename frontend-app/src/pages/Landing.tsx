import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { Activity, ArrowRight, FlaskConical, GitBranch, Lightbulb, Network, ShieldCheck } from "lucide-react";
import { Logo } from "../components/art";
import { RingsArt } from "../components/art/Rings";
import { GlowTile } from "../components/art/Glow";
import { BeforeAfter, CapabilityMarks, CausalPlayground } from "../components/art/Interactive";
import { Button } from "../components/ui";
import { useAuth } from "../store/auth";
import "../styles/warm.css";

const FEATURES = [
  { kind: "network" as const, i: Network, t: "Causal discovery", d: "Finds directed cause-and-effect between your sensors, not just things that move together." },
  { kind: "rings" as const, i: GitBranch, t: "Root cause ranking", d: "Ranks the likely root causes of every incident and shows the evidence behind each one." },
  { kind: "chart" as const, i: Activity, t: "Predictive monitoring", d: "Trends, anomaly markers and sensor checks that tell a failing plant from a failing sensor." },
  { kind: "rings" as const, i: FlaskConical, t: "What-if simulation", d: "Test a change on the model, not the plant, and see what it does downstream." },
  { kind: "steps" as const, i: Lightbulb, t: "Smallest safe fix", d: "Searches for the cheapest change that brings everything back into range." },
  { kind: "rings" as const, i: ShieldCheck, t: "Honest confidence", d: "Every result states how sure it is and what it cannot tell you." },
];
const STEPS = [
  { n: "01", kind: "network" as const, icon: Network, t: "Discover", d: "Upload your time-series data. Causyx checks it, finds anomalies and builds a causal graph." },
  { n: "02", kind: "rings" as const, icon: GitBranch, t: "Diagnose", d: "Each incident gets ranked root causes, with the evidence for and against." },
  { n: "03", kind: "steps" as const, icon: Lightbulb, t: "Intervene", d: "Try changes in the simulator, compare options and get the smallest effective action." },
];
const fade = { initial: { opacity: 0, y: 18 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true, margin: "-60px" }, transition: { duration: .5 } };
const go = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });

export default function Landing() {
  const nav = useNavigate(), { user } = useAuth();
  const start = () => nav(user ? "/overview" : "/login");
  return (
    <div className="landing warm">
      <div className="w-canvas">
        <div className="w-frame">
          <header className="w-nav">
            <span className="w-brand"><Logo size={34} /><span><b>Causyx</b></span></span>
            <nav className="w-links" aria-label="Main">
              <button className="lnk" onClick={() => go("about")}>About</button>
              <button className="lnk" onClick={() => go("features")}>Features</button>
              <button className="lnk" onClick={() => go("demo")}>Try it</button>
              <Button variant="primary" size="sm" onClick={start}>{user ? "Open dashboard" : "Sign in"}</Button>
            </nav>
          </header>
          <section className="w-hero">
            <svg className="w-blob" viewBox="0 0 700 520" preserveAspectRatio="none" aria-hidden><path d="M0 0H560C610 40 650 90 560 170C480 245 470 300 560 360C640 415 650 480 600 520H0Z" /></svg>
            <i className="w-orb" style={{ width: 58, height: 58, left: "47%", top: "17%" }} aria-hidden /><i className="w-orb" style={{ width: 66, height: 66, left: "49%", bottom: "20%" }} aria-hidden />
            <div className="w-vert" aria-hidden>Causal digital twin</div>
            <div className="w-copy">
              <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .55 }}>
                <h1 className="w-h1">Discover why<br />systems fail.<em>Diagnose. Intervene.</em></h1>
                <p className="w-lead">Causyx finds the real cause behind a failure, ranks it with evidence, and tests the smallest fix before anyone touches the plant.</p>
                <div className="w-cta"><Button variant="primary" size="lg" onClick={start} icon={<ArrowRight size={16} />}>{user ? "Open dashboard" : "Get started"}</Button><Button size="lg" onClick={() => go("demo")}>See it in action</Button></div>
                <div className="w-chips"><span>Causal graph</span><span>Root causes</span><span>What-if tests</span></div>
              </motion.div>
            </div>
            <motion.div className="w-art" initial={{ opacity: 0, scale: .94 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: .8, delay: .1 }}><RingsArt /></motion.div>
          </section>
        </div>
      </div>

      <section className="w-strip"><div className="w-wrap"><CapabilityMarks /></div></section>

      <section id="demo" className="w-sec"><div className="w-wrap">
        <motion.div {...fade}><div className="eyebrow">Try it</div><h2 className="w-h2">See how a fault travels, and how a fix changes the outcome</h2></motion.div>
        <div className="w-demo"><motion.div className="card" {...fade}><CausalPlayground /></motion.div><motion.div className="card" {...fade} transition={{ duration: .5, delay: .1 }}><BeforeAfter /></motion.div></div>
      </div></section>

      <section id="features" className="w-sec alt"><div className="w-wrap">
        <motion.div {...fade}><div className="eyebrow">Features</div><h2 className="w-h2">Everything between a sensor alarm and a decision</h2></motion.div>
        <div className="w-bento">{FEATURES.map((f, k) => (
          <motion.div key={f.t} className={`w-b${k}`} {...fade} transition={{ duration: .45, delay: k * .05 }}><GlowTile className="hov" kind={f.kind} icon={f.i} title={f.t} text={f.d} /></motion.div>
        ))}</div>
        <div id="process" className="w-process">
          <motion.div {...fade} style={{ textAlign: "center" }}><span className="pill">Process</span><h2 className="w-h2" style={{ margin: "14px auto 0", maxWidth: "none" }}>From alarm to decision, clear and done</h2><p className="muted" style={{ margin: "10px auto 0", maxWidth: "52ch" }}>No guesswork and no blind changes. Three steps that end in a tested decision.</p></motion.div>
          <div className="w-steps">{STEPS.map((st, k) => (
            <motion.div key={st.n} {...fade} transition={{ duration: .45, delay: k * .08 }}><GlowTile className="center hov" kind={st.kind} icon={st.icon} title={st.t} text={st.d}><span className="num" style={{ position: "absolute", top: 18, left: 20 }}>{st.n}</span></GlowTile></motion.div>
          ))}</div>
        </div>
      </div></section>

      <section id="about" className="w-sec"><div className="w-wrap w-about">
        <motion.div {...fade}><div className="eyebrow">About</div><h2 className="w-h2">Built for the moment after the alarm</h2>
          <p className="muted" style={{ marginTop: 14, maxWidth: "52ch", lineHeight: 1.7 }}>When a plant starts to drift, the loudest sensor is rarely the cause. Causyx learns how your variables influence each other, so it can point to where the problem began and what is safe to change.</p>
          <ul><li>Your projects are saved so you can reopen them any time.</li><li>Results are model estimates, to be reviewed by your engineers before acting.</li></ul></motion.div>
        <motion.div className="card w-cta-card" {...fade}><h3 style={{ fontSize: 22 }}>See it on a sample plant in under a minute</h3><p className="muted" style={{ margin: "8px 0 18px" }}>Create a free local profile or continue as a guest. Nothing leaves your machine.</p><Button variant="primary" size="lg" onClick={start} icon={<ArrowRight size={16} />}>{user ? "Open dashboard" : "Get started"}</Button></motion.div>
      </div></section>

      <footer className="w-foot"><div className="w-wrap row between wrap"><span className="row" style={{ gap: 10 }}><Logo size={24} /><b>Causyx</b><span>Discover. Diagnose. Intervene.</span></span><span>Model-based estimates, not guarantees.</span></div></footer>
    </div>
  );
}
