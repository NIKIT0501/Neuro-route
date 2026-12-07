import { h, pageHead, panel, btn, field, input, segmented, toggle, mount, toast, confirmDialog, kv, badge, errorBlock, withBusy } from "../ui.js";
import { store } from "../store.js";
import { api, describeError, baseUrl } from "../api.js";
import { health, pollHealth } from "../data.js";

const SWATCHES = [
  ["#0C0D0E", "Ink", "Page background, deepest surface"], ["#595C5E", "Slate", "Borders, dividers, inactive marks"], ["#A4ACB3", "Mist", "Secondary and muted text"],
  ["#CAD6E0", "Steel", "Emphasised secondary text, chart lines"], ["#DBE4E8", "Frost", "Primary text"], ["#3349D8", "Indigo", "Interactive accent, selection, root cause"],
];

export async function render(ctx) {
  const st = store.get();
  const base = input({ value: st.apiBase, placeholder: `Same origin (${window.location.origin})`, "aria-label": "API base URL" });
  const result = h("div");
  const test = btn("Save and test", { variant: "primary", onClick: async () => {
    store.set({ apiBase: base.value.trim() });
    try { await withBusy(test, async () => { await pollHealth(); if (!health.ok) throw new Error("No response from that address."); }); mount(result, h("div", { class: "callout" }, h("b", null, "Connected. "), `Using ${baseUrl()}`)); }
    catch (e) { mount(result, errorBlock({ title: "Cannot reach the API", message: `Nothing answered at ${baseUrl()}. Check the address and that the server is running.`, issues: [] })); }
  } });

  return h("div", null, pageHead("System", "Settings", "Preferences are stored in this browser only."),
    h("div", { class: "grid" },
      h("div", { class: "c-6" }, h("div", { class: "stack" },
        panel("Connection", h("div", { class: "stack" }, field("API base URL", base, "Leave empty when the page is served by the API itself."), h("div", { class: "row" }, test), result)),
        panel("Appearance", h("div", { class: "stack" },
          h("div", { class: "field" }, h("label", null, "Theme"), segmented([{ value: "light", label: "Light" }, { value: "dark", label: "Dark" }], st.theme, (v) => store.set({ theme: v }))),
          h("div", { class: "field" }, h("label", null, "Density"), segmented([{ value: "comfortable", label: "Comfortable" }, { value: "compact", label: "Compact" }], st.density, (v) => store.set({ density: v }))),
          toggle("Reduce motion", st.reduceMotion, (v) => store.set({ reduceMotion: v })), toggle("Start with the sidebar collapsed", st.sidebarCollapsed, (v) => store.set({ sidebarCollapsed: v })))),
        panel("Causal graph defaults", h("div", { class: "stack" },
          h("div", { class: "field" }, h("label", null, "Minimum edge confidence ", h("span", { class: "mono small", id: "mc" }, st.graphMinConfidence.toFixed(2))), h("input", { class: "range", type: "range", min: 0, max: 1, step: 0.05, value: st.graphMinConfidence, oninput: (e) => { document.getElementById("mc").textContent = (+e.target.value).toFixed(2); }, onchange: (e) => store.set({ graphMinConfidence: +e.target.value }) })),
          toggle("Show edge labels (sign and lag)", st.graphEdgeLabels, (v) => store.set({ graphEdgeLabels: v })))),
        panel("Data", h("div", { class: "stack" }, h("p", { class: "muted small" }, "Forgetting the selection does not delete anything on the server. It only clears which dataset and run this page is showing."),
          h("div", { class: "row" }, btn("Forget current selection", { onClick: () => { store.resetSelection(); toast("Selection cleared."); ctx.navigate("overview"); } }),
            btn("Reset all settings", { onClick: async () => { if (await confirmDialog("Reset all settings?", "This restores the defaults and clears the current selection.", "Reset")) { store.resetAll(); toast("Settings reset."); } } })))))),
      h("div", { class: "c-6" }, h("div", { class: "stack" },
        panel("Colour system", h("div", { class: "stack", style: { gap: "0" } }, SWATCHES.map(([hex, name, use]) => h("div", { class: "row", style: { gap: "14px", flexWrap: "nowrap", padding: "10px 0", borderBottom: "1px solid var(--line-faint)" } },
          h("span", { style: { width: "34px", height: "34px", background: hex, border: "1px solid var(--line-strong)", flex: "none" }, "aria-hidden": "true" }), h("div", { class: "grow" }, h("div", null, name), h("div", { class: "micro muted" }, use)), h("span", { class: "mono small muted" }, hex))))),
        panel("Keyboard", kv({ "Jump to a screen": h("span", null, h("span", { class: "kbd" }, "Ctrl"), " + ", h("span", { class: "kbd" }, "K")), "Close a dialog": h("span", { class: "kbd" }, "Esc"), "Open a graph node": h("span", null, h("span", { class: "kbd" }, "Tab"), " then ", h("span", { class: "kbd" }, "Enter")) })),
        panel("About", kv({ Service: health.info ? health.info.service : "–", "API version": health.info ? h("span", { class: "mono" }, health.info.version) : "–", Data: "Synthetic only. Nothing here has been validated on a real plant.", Confidence: "Levels are evidence indices, not calibrated probabilities." }))))));
}
