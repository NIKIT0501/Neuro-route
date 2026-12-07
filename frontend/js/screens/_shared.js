// Pieces shared by several screens.
import { h, emptyState, btn, select, labelOf, title, sevBadge, levelBadge, fmtRange, pct } from "../ui.js";
import { store } from "../store.js";
import { hasRun } from "../data.js";

export function noRun(ctx, what) {
  return h("div", { class: "panel" }, h("div", { class: "panel-body" },
    emptyState("Nothing to show yet", `${what} needs an analysed dataset. Generate a synthetic plant (about a minute) or pick an existing one from the run menu in the top bar.`,
      btn("Generate synthetic data", { variant: "primary", ico: "play", onClick: ctx.openGenerate }))));
}
export const guard = (ctx, what) => (hasRun() ? null : noRun(ctx, what));

export function incidentSelect(incidents, selectedId) {
  if (!incidents.length) return h("span", { class: "muted small" }, "No incidents in this run");
  return select(incidents.map((i) => ({ value: i.id, label: `${i.id} · ${title(i.kind)}${i.top_root_candidate ? " · " + labelOf(i.top_root_candidate) : ""}` })), selectedId, (v) => store.set({ incidentId: v }), "sm");
}
export const incidentMeta = (i) => h("span", { class: "row", style: { gap: "8px" } }, sevBadge(i.max_severity), h("span", { class: "muted small" }, fmtRange(i.start, i.end)));
export const kindLabel = (k) => ({ failure: "Failure", operating_condition_change: "Operating change", unexplained: "Unexplained", transient: "Transient" }[k] || title(k));
export { levelBadge, pct };
