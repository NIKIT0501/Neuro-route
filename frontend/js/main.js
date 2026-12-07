// App shell: sidebar, top bar, hash router, run switcher, command palette, demo-data wizard.
import { store } from "./store.js";
import { api, describeError } from "./api.js";
import { bootstrap, analyseDataset, selectRun, health, pollHealth, hasRun } from "./data.js";
import { h, s, mount, icon, iconBtn, btn, field, input, openModal, dropdown, toast, errorBlock, loadingBlock, fmt } from "./ui.js";

export const SCREENS = [
  { id: "overview", label: "Overview", group: "Monitor", icon: "overview" },
  { id: "monitor", label: "System Monitor", group: "Monitor", icon: "monitor" },
  { id: "data", label: "Data Explorer", group: "Monitor", icon: "database" },
  { id: "anomalies", label: "Anomaly Detection", group: "Monitor", icon: "alert" },
  { id: "causal", label: "Causal Intelligence", group: "Analyse", icon: "graph" },
  { id: "rootcause", label: "Root Cause Analysis", group: "Analyse", icon: "root" },
  { id: "lab", label: "Intervention Lab", group: "Act", icon: "flask" },
  { id: "compare", label: "Scenario Comparison", group: "Act", icon: "compare" },
  { id: "optimize", label: "Optimization Center", group: "Act", icon: "target" },
  { id: "status", label: "API & System Status", group: "System", icon: "api" },
  { id: "settings", label: "Settings", group: "System", icon: "settings" },
];

const ctx = {
  navigate: (id) => { location.hash = `#/${id}`; },
  rerender: () => route(),
  openGenerate: () => openGenerateModal(),
  store,
};

// ---------- shell ----------
function brandMark() {
  return s("svg", { class: "brand-mark", viewBox: "0 0 32 32", "aria-hidden": "true" },
    s("rect", { x: 3, y: 3, width: 10, height: 10, style: { fill: "var(--accent)" } }), s("rect", { x: 19, y: 19, width: 10, height: 10, style: { fill: "var(--fg-1)" } }),
    s("path", { d: "M13 8h6a5 5 0 0 1 5 5v6", style: { fill: "none", stroke: "var(--fg-2)", "stroke-width": 1.6 } }));
}

const app = h("div", { class: "app" });
const view = h("main", { class: "content", id: "view", tabindex: "-1" });
const crumbSection = h("span", { class: "crumb-section" });
const crumbTitle = h("span", { class: "crumb-title" });
const ctxChip = h("button", { class: "btn sm", type: "button", "aria-haspopup": "menu", onclick: () => openRunMenu() });
const healthBtn = h("button", { class: "btn sm ghost", type: "button", title: "API status", onclick: () => ctx.navigate("status") });
const navButtons = new Map();

function buildNav() {
  const nav = h("nav", { class: "nav", "aria-label": "Primary" });
  [...new Set(SCREENS.map((x) => x.group))].forEach((g) => {
    const grp = h("div", { class: "nav-group" }, h("div", { class: "nav-label" }, g));
    SCREENS.filter((x) => x.group === g).forEach((sc) => {
      const b = h("button", { class: "nav-item", type: "button", title: sc.label, onclick: () => { ctx.navigate(sc.id); app.classList.remove("drawer-open"); } }, icon(sc.icon), h("span", null, sc.label));
      navButtons.set(sc.id, b); grp.append(b);
    });
    nav.append(grp);
  });
  return nav;
}

function layoutShell() {
  const sidebar = h("aside", { class: "sidebar" },
    h("div", { class: "brand" }, brandMark(), h("div", { class: "brand-name" }, "NeuroRoute ", h("span", null, "· CausalTwin"))),
    buildNav(),
    h("div", { class: "nav-foot" }, h("button", { class: "nav-item", type: "button", title: "Collapse sidebar", onclick: toggleSidebar }, icon("panel"), h("span", { class: "hide-collapsed" }, "Collapse"))));
  const top = h("header", { class: "topbar" },
    h("button", { class: "icon-btn menu-btn", type: "button", "aria-label": "Open menu", onclick: () => app.classList.toggle("drawer-open") }, icon("menu")),
    h("div", { class: "crumb" }, crumbSection, crumbTitle), h("div", { class: "top-spacer" }),
    h("div", { class: "top-actions" }, ctxChip,
      h("button", { class: "btn sm ghost", type: "button", onclick: openPalette, "aria-label": "Search and jump" }, icon("search"), h("span", { class: "kbd" }, "Ctrl K")),
      h("button", { id: "theme-btn", class: "icon-btn theme-toggle", type: "button", onclick: () => store.set({ theme: store.get().theme === "light" ? "dark" : "light" }) }, h("span", { class: "sun" }, icon("sun")), h("span", { class: "moon" }, icon("moon"))),
      healthBtn));
  const scrim = h("div", { class: "scrim", onclick: () => app.classList.remove("drawer-open"), hidden: true });
  app.append(sidebar, h("div", { class: "main" }, top, view));
  app.append(scrim);
  new MutationObserver(() => { scrim.hidden = !app.classList.contains("drawer-open"); }).observe(app, { attributes: true, attributeFilter: ["class"] });
  document.getElementById("root").append(app);
}

function toggleSidebar() { store.set({ sidebarCollapsed: !store.get().sidebarCollapsed }); }
function applySettings() {
  const st = store.get();
  document.documentElement.dataset.density = st.density;
  document.documentElement.dataset.theme = st.theme;
  const tc = document.querySelector('meta[name="theme-color"]'); if (tc) tc.content = st.theme === "light" ? "#DBE4E8" : "#0C0D0E";
  const tb = document.getElementById("theme-btn"); if (tb) { tb.setAttribute("aria-label", st.theme === "light" ? "Switch to dark theme" : "Switch to light theme"); tb.title = tb.getAttribute("aria-label"); }
  document.documentElement.dataset.motion = st.reduceMotion ? "reduce" : "";
  const narrow = window.matchMedia("(max-width: 1024px)").matches;
  app.classList.toggle("collapsed", st.sidebarCollapsed || (narrow && !app.classList.contains("force-open")));
  paintChrome();
}
function paintChrome() {
  const st = store.get();
  mount(ctxChip, hasRun() ? [h("span", { class: "dot on" }), h("span", { class: "mono" }, st.causalRunId), icon("down")] : [h("span", { class: "dot off" }), "No data loaded", icon("down")]);
  mount(healthBtn, h("span", { class: `dot ${health.ok ? "on" : "off"}` }), h("span", { class: "hide-narrow" }, health.ok == null ? "Checking…" : health.ok ? "API online" : "API offline"));
}
health.listeners.add(paintChrome);

// ---------- run switcher ----------
async function openRunMenu() {
  try {
    const { items } = await api.get("/datasets");
    const st = store.get();
    const menu = items.slice().reverse().map((d) => ({ label: d.name, sub: `${fmt(d.n_rows)} rows · ${d.id}`, value: d.id, current: d.id === st.datasetId }));
    dropdown(ctxChip, [...menu, ...(menu.length ? [{ sep: true }] : []), { label: "Generate new synthetic dataset…", value: "__new" }], async (it) => {
      if (it.value === "__new") return openGenerateModal();
      const runs = (await api.get(`/datasets/${it.value}/causal-runs`)).items;
      if (runs.length) {
        const run = runs.slice().sort((a, b) => String(a.created_at).localeCompare(String(b.created_at))).pop();
        selectRun(it.value, run.run_id, null); toast(`Switched to ${it.label}`);
      } else openProgress(`Analysing ${it.label}`, ["Anomaly detection", "Causal discovery", "Root-cause ranking"], (step) => analyseDataset(it.value, step, 0));
    });
  } catch (e) { toast(describeError(e).message, { error: true, title: "Cannot list datasets" }); }
}

// ---------- long-running pipeline modal ----------
function openProgress(titleText, steps, job) {
  const rows = steps.map((t) => h("li", { style: { display: "flex", gap: "12px", alignItems: "center", padding: "10px 0", borderBottom: "1px solid var(--line-faint)" } }, h("span", { class: "dot off" }), h("span", { class: "grow" }, t), h("span", { class: "micro muted" }, "Waiting")));
  const body = h("div", null, h("ul", { class: "list", style: { gap: 0 } }, rows), h("div", { id: "prog-msg", style: { marginTop: "16px" } }));
  const modal = openModal({ title: titleText, body, onClose: () => {} });
  const paint = (i, state) => {
    const r = rows[i]; if (!r) return;
    const dot = r.children[0], lab = r.children[2];
    dot.className = state === "done" ? "dot on" : state === "run" ? "dot on" : "dot off";
    lab.textContent = state === "done" ? "Done" : state === "run" ? "Running…" : "Waiting";
    if (state === "run") dot.style.animation = "pulse 1s ease-in-out infinite";
    else dot.style.animation = "";
  };
  const start = async () => {
    mount(body.querySelector("#prog-msg"));
    rows.forEach((_, i) => paint(i, "wait"));
    try { await job(paint); modal.close(); toast("Analysis ready. Open any screen to explore it.", { title: "Done" }); if (location.hash === "#/" || !location.hash) ctx.navigate("overview"); route(); }
    catch (e) { mount(body.querySelector("#prog-msg"), errorBlock(describeError(e), start)); }
  };
  const style = document.createElement("style"); style.textContent = "@keyframes pulse{50%{opacity:.35}}"; modal.el.append(style);
  start();
}

export function openGenerateModal() {
  const name = input({ value: "Synthetic plant", "aria-label": "Dataset name" });
  const seed = input({ type: "number", value: "11", min: "0" });
  const rowsIn = input({ type: "number", value: "6000", min: "2000", max: "200000", step: "1000" });
  const m = openModal({
    title: "Generate synthetic plant data",
    body: h("div", { class: "stack" },
      h("p", { class: "muted" }, "Creates a labelled industrial dataset (known causal structure, injected faults and sensor problems), then runs anomaly detection, causal discovery and root-cause ranking. About a minute for 6,000 rows on a typical laptop."),
      field("Name", name), h("div", { class: "grid" }, h("div", { class: "c-6" }, field("Random seed", seed)), h("div", { class: "c-6" }, field("Rows (time steps)", rowsIn, "2,000 to 200,000"))),
      h("div", { class: "callout plain" }, "All data here is synthetic. Results describe how the method behaves on a simulated plant, not on a real one.")),
    footer: [btn("Cancel", { onClick: () => m.close() }), btn("Generate and analyse", { variant: "primary", ico: "play", onClick: () => {
      const p = { name: name.value.trim() || undefined, seed: Math.max(0, parseInt(seed.value, 10) || 0), n_steps: Math.min(200000, Math.max(2000, parseInt(rowsIn.value, 10) || 6000)) };
      m.close();
      openProgress("Building your first analysis", ["Generate and validate data", "Anomaly detection", "Causal discovery", "Root-cause ranking"], (step) => bootstrap(p, step));
    } })],
  });
}

// ---------- command palette ----------
function openPalette() {
  let idx = 0, items = SCREENS;
  const list = h("div", { class: "palette-list", role: "listbox" });
  const draw = () => mount(list, items.map((it, i) => h("button", { class: "palette-item", role: "option", "aria-selected": String(i === idx), onclick: () => go(it) }, icon(it.icon), h("span", { class: "grow" }, it.label), h("span", { class: "micro muted" }, it.group))));
  const go = (it) => { m.close(); ctx.navigate(it.id); };
  const q = input({ placeholder: "Jump to a screen…", "aria-label": "Search screens", oninput: () => { const t = q.value.toLowerCase(); items = SCREENS.filter((x) => x.label.toLowerCase().includes(t)); idx = 0; draw(); },
    onkeydown: (e) => { if (e.key === "ArrowDown") { idx = Math.min(items.length - 1, idx + 1); draw(); e.preventDefault(); } else if (e.key === "ArrowUp") { idx = Math.max(0, idx - 1); draw(); e.preventDefault(); } else if (e.key === "Enter" && items[idx]) go(items[idx]); } });
  const m = openModal({ title: "Jump to", body: h("div", null, q, list), cls: "palette" });
  m.el.querySelector(".modal-head").style.display = "none"; m.el.querySelector(".modal-body").style.padding = "0"; draw(); q.focus();
}

// ---------- router ----------
let token = 0;
async function route() {
  const id = (location.hash.replace(/^#\/?/, "").split(/[?/]/)[0]) || "overview";
  const sc = SCREENS.find((x) => x.id === id) || SCREENS[0];
  navButtons.forEach((b, k) => (k === sc.id ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current")));
  crumbSection.textContent = sc.group; crumbTitle.textContent = sc.label; document.title = `${sc.label} · NeuroRoute`;
  const my = ++token;
  mount(view, loadingBlock(5));
  try {
    const mod = await import(`./screens/${sc.id}.js`);
    const node = await mod.render(ctx);
    if (my !== token) return;
    mount(view, node); view.scrollTop = 0; window.scrollTo(0, 0);
    view.style.animation = "none"; void view.offsetWidth; view.style.animation = "";
  } catch (e) {
    if (my !== token) return;
    console.error(e);
    mount(view, errorBlock(describeError(e), route));
  }
}

// ---------- boot ----------
layoutShell();
applySettings();
let lastSel = `${store.get().causalRunId}|${store.get().incidentId}`;
store.subscribe((st, patch) => {
  applySettings();
  if ("sidebarCollapsed" in patch) return;
  const now = `${st.causalRunId}|${st.incidentId}`;
  if (("apiBase" in patch) || now !== lastSel) { lastSel = now; if ("apiBase" in patch) api.clearCache(); route(); }
});
window.addEventListener("hashchange", () => { closeAll(); route(); });
window.addEventListener("resize", () => applySettings());
window.addEventListener("keydown", (e) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openPalette(); } });
function closeAll() { app.classList.remove("drawer-open"); }
pollHealth(); setInterval(pollHealth, 15000);
route();
