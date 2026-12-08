import { useMemo } from "react";
import { motion } from "framer-motion";
import type { GraphView } from "../api/types";
import { layeredLayout } from "../lib/graphLayout";

/** Compact, non-interactive rendering of the real causal graph (the full React Flow graph lives on Causal Discovery). */
export function MiniGraph({ graph, height = 260 }: { graph: GraphView; height?: number }) {
  const W = 190, H = 40;
  const pos = useMemo(() => layeredLayout(graph.nodes, graph.edges, { w: W, h: H, gx: 22, gy: 40, orient: "LR" }), [graph]);
  const P = new Map(pos.map((p) => [p.id, p]));
  const maxX = Math.max(...pos.map((p) => p.x)) + W + 8, maxY = Math.max(...pos.map((p) => p.y)) + H + 8;
  return (
    <svg viewBox={`-4 -4 ${maxX + 8} ${maxY + 8}`} style={{ width: "100%", height, display: "block" }} role="img" aria-label="Compact causal graph">
      <defs><linearGradient id="mg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#E8743B" /><stop offset="1" stopColor="#C2551F" /></linearGradient></defs>
      {graph.edges.map((e, i) => { const a = P.get(e.source), b = P.get(e.target); if (!a || !b) return null; const x1 = a.x + W, y1 = a.y + H / 2, x2 = b.x, y2 = b.y + H / 2, mx = (x1 + x2) / 2;
        return <motion.path key={e.id} d={`M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2}`} fill="none" stroke={e.on_root_path ? "url(#mg)" : "#EBCFBB"} strokeWidth={e.on_root_path ? 2.6 : 1.3} strokeDasharray={e.style === "dashed" ? "5 4" : e.style === "dotted" ? "1.5 4" : undefined} initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: .9, delay: i * .05 }} />; })}
      {graph.nodes.map((n) => { const p = P.get(n.id)!; const root = !!n.root_cause;
        return <g key={n.id}><rect x={p.x} y={p.y} width={W} height={H} rx={10} fill={root ? "url(#mg)" : n.downstream_impact ? "#FDEFE3" : "#fff"} stroke={root ? "none" : n.downstream_impact ? "#E8743B" : "#EBCFBB"} strokeDasharray={n.exogenous ? "3 3" : undefined} />
          <text x={p.x + 12} y={p.y + H / 2 + 4} fontSize="12" fontWeight="600" fill={root ? "#fff" : "#2B1B13"}>{n.label.length > 24 ? n.label.slice(0, 23) + "…" : n.label}</text></g>; })}
    </svg>
  );
}
