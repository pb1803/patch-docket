import { useMemo } from "react";
import { ReactFlow, Background, Controls, MarkerType, type Edge, type Node } from "@xyflow/react";

export type SourceRelation = { from: string; to: string; evidence_line: number };
export default function PublicArchitectureGraph({ relations }: { relations: SourceRelation[] }) {
  const graph = useMemo(() => {
    const paths = [...new Set(relations.flatMap(edge => [edge.from, edge.to]))].slice(0, 22);
    const nodes: Node[] = paths.map((path, index) => ({
      id: path,
      position: { x: (index % 3) * 230, y: Math.floor(index / 3) * 100 },
      data: { label: path },
      style: { border: "1px solid #dee3ee", borderRadius: 9, background: "#fff",
        padding: "10px", fontSize: 11, color: "#29334a", width: 195, overflowWrap: "anywhere" },
      draggable: false,
    }));
    const edges: Edge[] = relations
      .filter(item => paths.includes(item.from) && paths.includes(item.to))
      .map((item, index) => ({
        id: "source-" + index, source: item.from, target: item.to,
        markerEnd: { type: MarkerType.ArrowClosed, color: "#8491cb" },
        label: "line " + item.evidence_line,
        labelStyle: { fill: "#8590aa", fontSize: 9 },
        style: { stroke: "#8491cb", strokeWidth: 1.4 },
      }));
    return { nodes, edges };
  }, [relations]);
  return <div className="pd-graph" role="region" aria-label="Observed source dependency diagram">
    <ReactFlow nodes={graph.nodes} edges={graph.edges} fitView fitViewOptions={{ padding: 0.18 }}
      nodesDraggable={false} nodesConnectable={false} minZoom={0.35} maxZoom={1.7}>
      <Background gap={22} size={1} color="#eff0f6" />
      <Controls showInteractive={false}/>
    </ReactFlow>
  </div>;
}
