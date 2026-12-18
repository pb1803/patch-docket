import { useMemo, useState } from "react";
import {
  Background, Controls, Handle, MarkerType, MiniMap, Position,
  ReactFlow, type Edge, type Node, type NodeProps,
} from "@xyflow/react";
import { ArrowLeftRight, GitBranch, GitCommitHorizontal } from "lucide-react";
import type { GitEdge, ScanReport } from "./types";

type DocketData = { title: string; path: string; changed: boolean };

function DocketNode({ data, selected }: NodeProps<Node<DocketData>>) {
  return (
    <div className={"flow-node" + (data.changed ? " flow-node-changed" : "") + (selected ? " flow-selected" : "")}>
      <Handle type="target" position={Position.Left} />
      <div className="flow-node-icon">
        {data.changed ? <GitCommitHorizontal size={15}/> : <GitBranch size={15}/>}
      </div>
      <div className="flow-node-copy">
        <strong title={data.title}>{data.title}</strong>
        <small title={data.path}>{data.path}</small>
      </div>
      <Handle type="source" position={Position.Right} />
    </div>
  );
}
const nodeTypes = { docket: DocketNode };
const LIMIT = 110;

export function DependencyGraph({ report }: { report: ScanReport }) {
  const [selected, setSelected] = useState<string | null>(null);
  const [showImports, setShowImports] = useState(true);
  const [snapshot, setSnapshot] = useState<"index" | "head">("index");
  const graph = report.graph;
  const data = useMemo(() => {
    if (!graph) return { nodes: [] as Node<DocketData>[], edges: [] as Edge[], original: [] as GitEdge[] };
    const prioritized = new Set<string>();
    for (const n of graph.nodes) if (n.changed) prioritized.add(n.id);
    for (const item of report.affected_symbols.slice(0, 55)) {
      prioritized.add(item.node);
      prioritized.add(item.origin);
      for (const ref of item.evidence) {
        prioritized.add(ref.source);
        prioritized.add(ref.target);
      }
    }
    if (!prioritized.size) {
      for (const edge of graph.edges.slice(0, 38)) {
        prioritized.add(edge.source);
        prioritized.add(edge.target);
      }
    }
    const focused = graph.nodes.filter(n => prioritized.has(n.id)).slice(0, LIMIT);
    const kept = new Set(focused.map(n => n.id));
    const links = graph.edges.filter(e =>
      (e.snapshot || "index") === snapshot &&
      (showImports || e.kind === "calls") &&
      kept.has(e.source) && kept.has(e.target)
    ).slice(0, 220);
    const roles = new Map<string, number>();
    for (const n of focused) {
      const impact = report.affected_symbols.find(x => x.node === n.id);
      roles.set(n.id, n.changed ? 0 : impact ? Math.min(impact.hops, 4) : 3);
    }
    const grouped = new Map<number, typeof focused>();
    for (const n of focused) {
      const depth = roles.get(n.id) || 0;
      grouped.set(depth, [...(grouped.get(depth) || []), n]);
    }
    const nodes: Node<DocketData>[] = [];
    for (const [column, items] of grouped) {
      items.slice(0, 34).forEach((n, index) => {
        nodes.push({
          id: n.id, type: "docket",
          position: { x: column * 320, y: index * 96 },
          data: { title: n.symbol === "<module>" ? "module" : n.symbol,
            path: n.file, changed: n.changed },
        });
      });
    }
    const inView = new Set(nodes.map(n => n.id));
    const edges: Edge[] = links.filter(e => inView.has(e.source) && inView.has(e.target)).map((e, i) => ({
      id: [e.snapshot, e.source, e.target, e.line ?? i, i].join("-"),
      source: e.source, target: e.target, type: "smoothstep",
      label: e.kind === "calls" ? "calls" : "imports",
      labelStyle: { fontSize: 10, fill: "#77849b" },
      labelBgStyle: { fill: "#fff", fillOpacity: 0.95 },
      style: { stroke: e.kind === "calls" ? "#94a8df" : "#c6cfde", strokeWidth: 1.5 },
      markerEnd: { type: MarkerType.ArrowClosed, color: "#a3afc8" },
    }));
    return { nodes, edges, original: links };
  }, [graph, report.affected_symbols, showImports, snapshot]);
  const active = graph?.nodes.find(n => n.id === selected);
  const related = data.original.filter(e => e.source === selected || e.target === selected).slice(0, 15);

  if (!graph) return (
    <div className="empty-state"><GitBranch size={32}/><h3>Graph not included in report</h3><p>Run a new scan with the graph option enabled.</p></div>
  );
  return (
    <div className="graph-layout">
      <div className="graph-topline">
        <div>
          <h2>Dependency explorer</h2>
          <p>Consumer → dependency. Click a symbol to inspect source evidence.</p>
        </div>
        <div className="graph-control-group">
          <div className="segmented">
            <button className={snapshot === "index" ? "active" : ""} onClick={() => setSnapshot("index")}>Staged index</button>
            <button className={snapshot === "head" ? "active" : ""} onClick={() => setSnapshot("head")}>HEAD</button>
          </div>
          <label className="toggle-label"><input type="checkbox" checked={showImports} onChange={e => setShowImports(e.target.checked)} /> Imports</label>
        </div>
      </div>
      <div className="graph-card">
        <div className="flow-area">
          <ReactFlow
            nodes={data.nodes}
            edges={data.edges}
            nodeTypes={nodeTypes}
            fitView
            minZoom={0.15}
            maxZoom={1.8}
            nodesDraggable
            onNodeClick={(_, node) => setSelected(node.id)}
            onPaneClick={() => setSelected(null)}
            proOptions={{ hideAttribution: true }}
          >
            <Background gap={20} size={1} color="#e9edf7" />
            <MiniMap zoomable pannable nodeColor={n => n.data.changed ? "#536bd6" : "#cad5ea"} />
            <Controls />
          </ReactFlow>
          <div className="graph-legend">
            <span><i className="dot dot-blue"/> Changed</span>
            <span><i className="dot dot-slate"/> Reference</span>
            <span><ArrowLeftRight size={13}/> Arrows are source references</span>
          </div>
        </div>
        <aside className="graph-inspector">
          <div className="eyebrow">INSPECTOR</div>
          {active ? (
            <>
              <div className="inspector-symbol">{active.symbol}</div>
              <div className="mono muted break">{active.file}</div>
              <div className="pill-row"><span className={"pill" + (active.changed ? " pill-blue" : "")}>{active.changed ? "Changed symbol" : "Referenced symbol"}</span></div>
              <div className="divider"/>
              <div className="eyebrow">CONNECTED EVIDENCE</div>
              {related.length ? related.map((e, i) =>
                <div key={i} className="evidence-edge">
                  <span className="mono break">{e.source}</span>
                  <span className="edge-arrow">→ {e.kind}{e.line != null ? " · line " + e.line : ""}</span>
                  <span className="mono break">{e.target}</span>
                </div>
              ) : <p className="muted small">No visible edges for this snapshot.</p>}
            </>
          ) : (
            <div className="inspector-placeholder">
              <GitBranch size={24}/>
              <h3>Select a node</h3>
              <p>Explore the symbol, its file, and evidence connecting it to other code.</p>
            </div>
          )}
          <div className="inspector-note">AST references indicate possible impact, not observed runtime execution.</div>
        </aside>
      </div>
      <p className="subtle-caption">Showing a focused subset of up to {LIMIT} nodes from {graph.nodes.length.toLocaleString()} total. Graph paths are static and may miss dynamic dispatch.</p>
    </div>
  );
}
