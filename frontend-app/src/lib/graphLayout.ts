import type { GraphEdge, GraphNode } from "../api/types";

export interface Placed { id: string; x: number; y: number; layer: number }
/** Layered layout: causes on top, effects below. Longest-path layering with cycle-safe DFS, barycentre ordering. */
export function layeredLayout(nodes: GraphNode[], edges: GraphEdge[], opts: { w?: number; h?: number; gx?: number; gy?: number; orient?: "TB" | "LR" } = {}): Placed[] {
  const { w = 200, h = 60, gx = 36, gy = 84, orient = "TB" } = opts;
  const ids = nodes.map((n) => n.id), out = new Map<string, string[]>(), inn = new Map<string, string[]>();
  ids.forEach((i) => { out.set(i, []); inn.set(i, []); });
  const seen = new Set<string>(), stack = new Set<string>(), keep: [string, string][] = [];
  const dfs = (u: string) => { seen.add(u); stack.add(u); for (const e of edges.filter((x) => x.source === u && out.has(x.target))) { if (stack.has(e.target)) continue; keep.push([u, e.target]); if (!seen.has(e.target)) dfs(e.target); } stack.delete(u); };
  ids.forEach((i) => { if (!seen.has(i)) dfs(i); });
  keep.forEach(([s, t]) => { out.get(s)!.push(t); inn.get(t)!.push(s); });
  const layer = new Map<string, number>();
  const depth = (u: string, guard = 0): number => { if (layer.has(u)) return layer.get(u)!; if (guard > ids.length) return 0; const d = inn.get(u)!.length ? 1 + Math.max(...inn.get(u)!.map((p) => depth(p, guard + 1))) : 0; layer.set(u, d); return d; };
  ids.forEach((i) => depth(i));
  const nL = Math.max(0, ...layer.values()) + 1, cols: string[][] = Array.from({ length: nL }, () => []);
  ids.forEach((i) => cols[layer.get(i)!].push(i));
  const order = new Map<string, number>(); cols[0].forEach((i, k) => order.set(i, k));
  for (let l = 1; l < nL; l++) { cols[l].sort((a, b) => bary(a) - bary(b)); cols[l].forEach((i, k) => order.set(i, k)); }
  function bary(i: string) { const p = inn.get(i)!.filter((x) => order.has(x)); return p.length ? p.reduce((a, c) => a + order.get(c)!, 0) / p.length : 0; }
  const widest = Math.max(...cols.map((c) => c.length));
  const res: Placed[] = [];
  cols.forEach((c, l) => c.forEach((id, k) => {
    const span = c.length, off = (widest - span) / 2;
    if (orient === "TB") res.push({ id, layer: l, x: (k + off) * (w + gx), y: l * (h + gy) });
    else res.push({ id, layer: l, x: l * (w + gy + 20), y: (k + off) * (h + gx / 2) });
  }));
  return res;
}
