import { useMemo, useState } from "react";
import { ReactFlow, Background, Controls, MarkerType, type Edge, type Node } from "@xyflow/react";

export type SourceRelation = { from: string; to: string; evidence_line: number; kind?: string };
export default function PublicArchitectureGraph({ relations, repository }: { relations: SourceRelation[]; repository?: string }) {
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<SourceRelation | null>(null);
  const [direction, setDirection] = useState<"all" | "imports">("all");
  const graph = useMemo(() => {
    const matches = relations.filter(edge => (edge.from + " " + edge.to).toLowerCase().includes(query.toLowerCase()) &&
      (direction === "all" || !edge.kind || edge.kind === "static_import")).slice(0, 70);
    const paths = [...new Set(matches.flatMap(edge => [edge.from, edge.to]))].slice(0, 48);
    const incoming = new Map(paths.map(p => [p, 0]));
    for (const edge of matches) incoming.set(edge.to, (incoming.get(edge.to) || 0) + 1);
    const levels = new Map<string,number>();
    const walk = (path: string, seen: Set<string>): number => {
      if (levels.has(path)) return levels.get(path)!;
      if (seen.has(path)) return 0;
      const next = new Set(seen); next.add(path);
      const parents = matches.filter(edge => edge.to === path && edge.from !== path);
      const level = parents.length ? Math.min(5, Math.max(...parents.map(e => walk(e.from,next))) + 1) : 0;
      levels.set(path,level); return level;
    };
    paths.forEach(p => walk(p,new Set()));
    const rows = new Map<number,number>();
    const nodes: Node[] = paths.map(path => {
      const level = levels.get(path) || 0;
      const row = rows.get(level) || 0; rows.set(level,row+1);
      return { id:path, position:{x:level*270,y:row*105}, data:{label:path},
        style:{border:"1px solid #d9e1f0",borderRadius:10,background:"#fff",
          padding:12,fontSize:11,color:"#26344f",width:220,overflowWrap:"anywhere"},
        draggable:false };
    });
    const edges: Edge[] = matches.filter(e=>paths.includes(e.from)&&paths.includes(e.to)).map((e,i)=>({
      id:"dependency-"+i,source:e.from,target:e.to,
      markerEnd:{type:MarkerType.ArrowClosed,color:"#6979c7"},
      label:e.kind === "static_import" || !e.kind ? "imports" : e.kind,
      labelStyle:{fill:"#66748c",fontSize:10},
      style:{stroke:"#6979c7",strokeWidth:1.6}
    }));
    return {nodes,edges,relations:matches};
  },[relations,query,direction]);
  const evidence = selected && graph.relations.some(e=>e.from===selected.from&&e.to===selected.to) ? selected : null;
  return <div className="pd-architecture-explorer">
    <div className="pd-architecture-tools">
      <input aria-label="Filter architecture files" placeholder="Search source files..." value={query} onChange={e=>setQuery(e.target.value)}/>
      <select aria-label="Relationship type" value={direction} onChange={e=>setDirection(e.target.value as "all"|"imports")}>
        <option value="all">All observed links</option><option value="imports">Static imports</option>
      </select>
      <span>{graph.nodes.length} modules · {graph.edges.length} relationships</span>
    </div>
    {graph.nodes.length ? <div className="pd-graph" role="region" aria-label="Evidence-backed source dependency diagram">
      <ReactFlow nodes={graph.nodes} edges={graph.edges} fitView fitViewOptions={{padding:0.2}}
        nodesDraggable={false} nodesConnectable={false} minZoom={0.15} maxZoom={2}
        onEdgeClick={(_,edge)=>{const index=Number(edge.id.replace("dependency-",""));setSelected(graph.relations.filter(e=>graph.nodes.some(n=>n.id===e.from)&&graph.nodes.some(n=>n.id===e.to))[index]||null);}}>
        <Background gap={22} size={1} color="#eff0f6"/><Controls showInteractive={false}/>
      </ReactFlow>
    </div> : <p>No observed source relationships match this filter. This does not prove the repository has no dependencies.</p>}
    {evidence && <div className="pd-architecture-evidence"><strong>Source evidence</strong>
      <p><code>{evidence.from}</code> imports <code>{evidence.to}</code></p>
      <p>Observed at line {evidence.evidence_line} in {evidence.from}.</p>
      {repository && <a href={"https://github.com/"+repository+"/blob/HEAD/"+evidence.from.split("/").map(encodeURIComponent).join("/")+"#L"+evidence.evidence_line} target="_blank" rel="noreferrer">Inspect source on GitHub</a>}
    </div>}
    <p className="pd-architecture-disclaimer">Arrows represent observed source dependencies, not runtime network traffic. Sampled analysis may omit relationships.</p>
  </div>;
}
