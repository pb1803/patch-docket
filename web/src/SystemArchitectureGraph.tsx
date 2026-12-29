import { useMemo, useState } from "react";
import { ReactFlow, Background, Controls, MarkerType, type Edge, type Node } from "@xyflow/react";
import { Download, Search, GitBranch, Layers3 } from "lucide-react";

export type ArchitectureEvidence = {path: string; line: number; method: string};
export type ArchitectureNode = {
 id: string; title: string; kind: string; description: string; file_count: number;
 confidence: string; layer: string; evidence: ArchitectureEvidence[];
 scripts?: string[]; declared_dependencies?: string[];
};
export type ArchitectureEdge = {
 id: string; from: string; to: string; kind: string; confidence: string;
 evidence: ArchitectureEvidence[]; source_file?: string; target_file?: string;
};
export type ArchitectureSystem = {
 schema_version: string; nodes: ArchitectureNode[]; edges: ArchitectureEdge[];
 coverage: {tracked_paths_considered:number;manifest_bodies_read:number;resolved_imports:number;
 displayed_nodes:number;displayed_edges:number; capped:boolean};
 interpretation: string; limitations: string[];
};
const kindLabels: Record<string,string> = {
 frontend:"Frontend",api:"API",worker:"Worker",database:"Database",infrastructure:"Infrastructure",
 module:"Source module",package:"Package",container:"Container",tests:"Tests",
 declared_service:"Compose service",
};
const kindColors: Record<string,string> = {
 frontend:"#eaf0ff",api:"#e9f4ff",worker:"#f7eefc",database:"#fff2e7",
 infrastructure:"#e7f5f2",module:"#f1f3f8",package:"#edf0ff",container:"#f2f6e8",
 tests:"#f6f5f1",declared_service:"#e7f4f6",
};
const layers:Record<string,number> = {frontend:0,api:1,worker:2,module:1,package:2,
 declared_service:2,database:3,container:3,infrastructure:3,tests:4};
function makeMermaid(nodes:ArchitectureNode[],edges:ArchitectureEdge[]):string {
 const ids = new Map(nodes.map((node,index)=>[node.id,"N"+index]));
 const lines=["flowchart LR"];
 for(const node of nodes){
   const title=(node.title+" · "+(kindLabels[node.kind]||node.kind)).replace(/[<>"{}]/g,"").slice(0,90);
   lines.push("  "+ids.get(node.id)+'["'+title+'"]');
 }
 for(const edge of edges){
   const from=ids.get(edge.from),to=ids.get(edge.to);
   if(from && to) lines.push("  "+from+" -->|"+edge.kind.replace(/[^\w ]/g," ").slice(0,40)+"| "+to);
 }
 return lines.join("\n")+"\n";
}
export default function SystemArchitectureGraph({system,repository,branch="main"}:{
 system: ArchitectureSystem;repository:string;branch?:string
}) {
 const [filter,setFilter]=useState("");
 const [kind,setKind]=useState("all");
 const [selected,setSelected]=useState<string|null>(null);
 const graph=useMemo(()=>{
   const relevant = system.nodes.filter(node=>
     (kind==="all" || node.kind===kind) &&
     (node.title+" "+node.kind+" "+node.description).toLowerCase().includes(filter.toLowerCase()));
   // Show adjacent nodes for a selected component so the relationship has context.
   const ids = new Set(relevant.map(n=>n.id));
   const visible = relevant.slice(0,65);
   const shown = new Set(visible.map(n=>n.id));
   const edges = system.edges.filter(e=>shown.has(e.from)&&shown.has(e.to)).slice(0,140);
   const rows=new Map<number,number>();
   const nodes:Node[]=visible.map(node=>{
     const column=layers[node.kind]??1;
     const row=rows.get(column)||0;
     rows.set(column,row+1);
     return {
       id:node.id,position:{x:column*285,y:row*112},data:{label:(
         <div className="pd-architecture-node">
           <span className="pd-architecture-node-kind">{kindLabels[node.kind]||node.kind}</span>
           <strong>{node.title}</strong>
           <small>{node.file_count?node.file_count+" tracked files":node.description}</small>
         </div>)},
       style:{border:selected===node.id?"2px solid #5569d6":"1px solid #dfe5f1",
         background:kindColors[node.kind]||"#f1f3f8",borderRadius:11,
         padding:10,width:220,boxShadow:"0 3px 10px #1d305a0b"},
       draggable:false,
     };
   });
   const lines:Edge[]=edges.map((edge,index)=>({
     id:edge.id,source:edge.from,target:edge.to,
     markerEnd:{type:MarkerType.ArrowClosed,color:edge.kind==="static_import"?"#6376cf":"#8d9aae"},
     style:{stroke:edge.kind==="static_import"?"#6376cf":"#8d9aae",
       strokeDasharray:edge.kind==="contains_manifest"?"5 5":undefined,strokeWidth:1.5},
     label:edge.kind==="static_import"?"imports":
       edge.kind==="declared_service_dependency"?"depends on":"declares",
     labelStyle:{fill:"#65718b",fontSize:10},
   }));
   return {nodes,edges:lines};
 },[system,kind,filter,selected]);
 const target=system.nodes.find(n=>n.id===selected);
 const incoming=selected?system.edges.filter(e=>e.to===selected):[];
 const outgoing=selected?system.edges.filter(e=>e.from===selected):[];
 const shownKinds=[...new Set(system.nodes.map(n=>n.kind))].sort();
 function exportDiagram(){
   const allowed=new Set(graph.nodes.map(n=>n.id));
   const mermaid=makeMermaid(system.nodes.filter(n=>allowed.has(n.id)),
     system.edges.filter(e=>allowed.has(e.from)&&allowed.has(e.to)));
   const blob=new Blob([mermaid],{type:"text/plain;charset=utf-8"});
   const objectUrl=URL.createObjectURL(blob);
   const link=document.createElement("a");
   link.href=objectUrl;link.download="patch-docket-architecture.mmd";
   document.body.append(link);link.click();link.remove();URL.revokeObjectURL(objectUrl);
 }
 function sourceLink(item:ArchitectureEvidence){
   return "https://github.com/"+repository+"/blob/"+encodeURIComponent(branch)+"/"+
     item.path.split("/").map(encodeURIComponent).join("/")+"#L"+item.line;
 }
 return <div className="pd-system-explorer">
   <div className="pd-system-heading">
     <div><h4>System architecture</h4><p>Evidence-backed components, configurations and source links</p></div>
     <button onClick={exportDiagram} title="Export editable Mermaid source"><Download size={15}/> Export diagram</button>
   </div>
   <div className="pd-system-toolbar">
     <label className="pd-system-search"><Search size={16}/>
       <input aria-label="Search architecture components" placeholder="Filter components…" value={filter} onChange={e=>setFilter(e.target.value)}/></label>
     <select aria-label="Component type" value={kind} onChange={e=>setKind(e.target.value)}>
       <option value="all">All component types</option>
       {shownKinds.map(k=><option value={k} key={k}>{kindLabels[k]||k}</option>)}
     </select>
     <span>{graph.nodes.length} nodes · {graph.edges.length} edges</span>
   </div>
   <div className="pd-system-layout">
     <div className="pd-system-canvas" role="region" aria-label="Interactive system architecture diagram">
       {graph.nodes.length ? <ReactFlow nodes={graph.nodes} edges={graph.edges}
           fitView fitViewOptions={{padding:0.25}} minZoom={0.15} maxZoom={2}
           nodesDraggable={false} nodesConnectable={false}
           onNodeClick={(_,node)=>setSelected(node.id)}
           onPaneClick={()=>setSelected(null)}>
         <Background color="#eef0f7" gap={20} size={1}/><Controls showInteractive={false}/>
       </ReactFlow> : <p>No components match this filter. Try clearing the search.</p>}
     </div>
     <aside className="pd-system-inspector" aria-label="Architecture evidence">
       {target ? <>
         <span className="pd-eyebrow">SELECTED COMPONENT</span>
         <h5>{target.title}</h5><span className="pd-kind-label">{kindLabels[target.kind]||target.kind}</span>
         <p>{target.description}</p>
         <small>{target.file_count} tracked files · {target.confidence} evidence</small>
         <strong>Source evidence</strong>
         {target.evidence.map((ev,i)=><a key={i} href={sourceLink(ev)} target="_blank" rel="noreferrer">
           {ev.path}:{ev.line} ↗</a>)}
         <strong>Relationships</strong>
         {![...incoming,...outgoing].length && <p>No observed cross-component connections in the scanned sample.</p>}
         {[...incoming,...outgoing].slice(0,16).map(edge=><div className="pd-system-evidence" key={edge.id}>
           <div><GitBranch size={13}/> {edge.kind.replaceAll("_"," ")}</div>
           <small>{edge.from===target.id?"To: "+edge.to.replace("component:",""):"From: "+edge.from.replace("component:","")}</small>
           {edge.evidence.map((ev,i)=><a key={i} href={sourceLink(ev)} target="_blank" rel="noreferrer">{ev.path}:{ev.line}</a>)}
         </div>)}
       </> : <>
         <Layers3 size={23}/><h5>Inspect a component</h5>
         <p>Select any node to see its source evidence and known connections.</p>
         <div className="pd-system-legend">
           <strong>Edge meaning</strong>
           <span>Solid blue — observed source import</span>
           <span>Gray — declared service relationship</span>
           <span>Dashed — manifest containment</span>
         </div>
       </>}
     </aside>
   </div>
   <div className="pd-system-coverage">
     <span>{system.coverage.tracked_paths_considered} tracked paths</span>
     <span>{system.coverage.manifest_bodies_read} manifests read</span>
     <span>{system.coverage.resolved_imports} source links found</span>
     {system.coverage.capped && <span>Diagram capped for readability</span>}
   </div>
   <p className="pd-architecture-disclaimer">{system.interpretation} This is not a complete runtime topology; incomplete or unavailable source may omit real dependencies.</p>
 </div>;
}
