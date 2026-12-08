import { when } from "./hooks";

const KIND: Record<string, string> = { whatif: "What-if", optimization: "Optimisation", comparison: "Comparison", analysis: "Analysis", scenario: "Scenario", baseline: "No action", combined: "Combined", optimized: "Optimised" };
export const kindLabel = (k: string) => KIND[k] ?? k.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());

const DETECTOR: Record<string, string> = { robust_z: "Sudden change", cusum: "Gradual drift", mahalanobis: "Combined pattern" };
export const detectorLabel = (m: string) => DETECTOR[m] ?? m.replace(/_/g, " ");

/** Replaces internal variable names and raw timestamps in backend sentences with the names and dates people see. */
export function humanize(text: string, labels: Record<string, string>): string {
  let out = text;
  Object.keys(labels).sort((a, b) => b.length - a.length).forEach((id) => { if (labels[id] && labels[id] !== id) out = out.split(id).join(labels[id]); });
  return out.replace(/\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?/g, (m) => when(m));
}

/** Hides generator details such as "(seed 11)" from dataset names. */
export const cleanName = (n: string) => n.replace(/\s*\((seed|random seed)\s*\d+\)/i, "").trim() || n;
