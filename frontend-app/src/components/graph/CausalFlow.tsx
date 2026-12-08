import { memo, useMemo } from "react";
import { Background, BackgroundVariant, Controls, Handle, MarkerType, MiniMap, Position, ReactFlow, type Edge, type Node, type NodeProps } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { AlertTriangle, Crosshair } from "lucide-react";
import type { GraphEdge, GraphNode } from "../../api/types";
import { layeredLayout } from "../../lib/graphLayout";
import "./graph.css";

type NData = { n: GraphNode; dim: boolean; sel: boolean };
const sevColor = (s?: string | null) => s === "CRITICAL" || s === "HIGH" ? "#C8362E" : s === "MEDIUM" ? "#E9A23B" : "#16A477";

const CNode = memo(function CNode({ data }: NodeProps<Node<NData>>) {
  const { n, dim, sel } = data;
  const cls = ["cf-node", n.root_cause ? "root" : "", n.downstream_impact ? "down" : "", n.exogenous ? "exo" : "", sel ? "sel" : "", dim ? "dim" : ""].join(" ");
  return (
    <div className={cls}>
      <Handle type="target" position={Position.Top} className="cf-h" /><Handle type="source" position={Position.Bottom} className="cf-h" />
      <div className="cf-top">{n.root_cause ? <span className="cf-tag root"><Crosshair size={10} /> Root cause</span> : n.downstream_impact ? <span className="cf-tag down">Downstream</span> : <span className="cf-tag">{n.role}</span>}
        {n.anomaly?.count > 0 && <span className="cf-anom" style={{ color: sevColor(n.anomaly.max_severity) }} title={`${n.anomaly.count} anomalies`}><AlertTriangle size={11} />{n.anomaly.count}</span>}</div>
      <div className="cf-label">{n.label}</div>
      <div className="cf-sub">{n.unit || "n/a"} · {n.component.replace(/_/g, " ")}</div>
    </div>
  );
});
const nodeTypes = { causal: CNode };

export function CausalFlow({ nodes, edges, selectedNode, selectedEdge, onNode, onEdge, onClear, edgeLabels, highlightRoot, height = 600 }: {
  nodes: GraphNode[]; edges: GraphEdge[]; selectedNode: string | null; selectedEdge: string | null; onNode: (id: string) => void; onEdge: (e: GraphEdge) => void; onClear: () => void; edgeLabels: boolean; highlightRoot: boolean; height?: number;
}) {
  const pos = useMemo(() => new Map(layeredLayout(nodes, edges, { w: 196, h: 74, gx: 40, gy: 90 }).map((p) => [p.id, p])), [nodes, edges]);
  const focus = useMemo(() => { const f = selectedNode; if (!f) return null; const s = new Set([f]); edges.forEach((e) => { if (e.source === f) s.add(e.target); if (e.target === f) s.add(e.source); }); return s; }, [selectedNode, edges]);
  const rfNodes: Node<NData>[] = useMemo(() => nodes.map((n) => ({ id: n.id, type: "causal", position: { x: pos.get(n.id)?.x ?? 0, y: pos.get(n.id)?.y ?? 0 }, data: { n: highlightRoot ? n : { ...n, root_cause: null, downstream_impact: false }, sel: selectedNode === n.id, dim: !!focus && !focus.has(n.id) }, draggable: true })), [nodes, pos, selectedNode, focus, highlightRoot]);
  const rfEdges: Edge[] = useMemo(() => edges.map((e) => {
    const root = highlightRoot && e.on_root_path, sel = selectedEdge === e.id, dim = !!focus && !(focus.has(e.source) && focus.has(e.target) && (e.source === selectedNode || e.target === selectedNode));
    const color = sel ? "#2B1B13" : root ? "#C2551F" : "#BFA796";
    return { id: e.id, source: e.source, target: e.target, type: "default", animated: root, label: edgeLabels ? `${e.sign}${e.contemporaneous ? " same time" : ` lag ${e.lag}`}` : undefined,
      markerEnd: { type: MarkerType.ArrowClosed, color, width: 16, height: 16 }, style: { stroke: color, strokeWidth: sel ? 2.8 : root ? 2.6 : 1.5, strokeDasharray: e.style === "dashed" ? "6 4" : e.style === "dotted" ? "2 4" : undefined, opacity: dim ? .14 : 1 },
      labelStyle: { fontSize: 10.5, fill: "#8B6F5E", fontWeight: 600 }, labelBgStyle: { fill: "#fff", fillOpacity: .9 }, labelBgPadding: [4, 2] as [number, number], labelBgBorderRadius: 6, interactionWidth: 20, data: { edge: e } };
  }), [edges, selectedEdge, selectedNode, focus, edgeLabels, highlightRoot]);
  return (
    <div className="cf" style={{ height }}>
      <ReactFlow nodes={rfNodes} edges={rfEdges} nodeTypes={nodeTypes} fitView fitViewOptions={{ padding: .18 }} minZoom={.25} maxZoom={1.8} proOptions={{ hideAttribution: true }} nodesConnectable={false} elementsSelectable
        onNodeClick={(_, n) => onNode(n.id)} onEdgeClick={(_, e) => onEdge((e.data as { edge: GraphEdge }).edge)} onPaneClick={onClear}>
        <Background variant={BackgroundVariant.Dots} gap={22} size={1.2} color="#EBCFBB" />
        <Controls showInteractive={false} position="bottom-left" />
        <MiniMap pannable zoomable position="bottom-right" nodeColor={(n) => ((n.data as NData).n.root_cause ? "#C2551F" : (n.data as NData).n.downstream_impact ? "#E8743B" : "#EBCFBB")} maskColor="rgba(247,249,252,.7)" style={{ width: 150, height: 96 }} />
      </ReactFlow>
    </div>
  );
}
