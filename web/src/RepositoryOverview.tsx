import { Layers, Network, Database, GitBranch, ExternalLink } from "lucide-react";
import type { ArchitectureSystem } from "./SystemArchitectureGraph";
const kinds:Record<string,string> = {
 frontend:"frontend application",api:"API/backend",worker:"background worker",
 database:"database configuration",infrastructure:"infrastructure",package:"package",
 declared_service:"Compose service",module:"module",tests:"test suite",
 container:"container build",route:"route declaration",
};
function githubFile(repository:string,branch:string,path:string,line:number){
 return "https://github.com/"+repository+"/blob/"+encodeURIComponent(branch)+"/"+
   path.split("/").map(encodeURIComponent).join("/")+"#L"+line;
}
export default function RepositoryOverview({system,repository,branch}:{
 system:ArchitectureSystem;repository:string;branch:string
}){
 const components=system.nodes.filter(x=>x.layer==="component");
 const manifests=system.nodes.filter(x=>x.layer==="manifest");
 const services=system.nodes.filter(x=>x.kind==="declared_service");
 const routes=system.nodes.filter(x=>x.kind==="route");
 const packages=manifests.filter(x=>x.kind==="package");
 const frameworks=[...new Set(manifests.flatMap(x=>x.frameworks||[]))].slice(0,12);
 const scripts=[...new Set(manifests.flatMap(x=>x.scripts||[]))].slice(0,12);
 const observed=system.edges.filter(x=>x.kind==="static_import").length;
 const notes=[
   components.length+" source components inferred from tracked paths. Component names and roles are conventions, not runtime process evidence.",
   manifests.length+" tracked build/dependency/infrastructure manifests recognized, "+system.coverage.manifest_bodies_read+" sampled for content.",
   services.length+" explicitly declared Compose services; no service health or actual network traffic was tested.",
   observed+" cross-component static import relationships and "+routes.length+" route declarations observed in the bounded source sample."
 ];
 return <section className="pd-newcomer" aria-label="Repository guide for new contributors">
   <div className="pd-newcomer-title"><div><span className="pd-eyebrow">FOR NEW CONTRIBUTORS</span>
     <h3>How this project is organized</h3></div><p>Grounded in tracked paths and configuration, not generated guesses.</p></div>
   <div className="pd-newcomer-grid">
     <article><Layers size={18}/><h4>Major components</h4>
       <p>{components.length} components detected in the inspected tree.</p>
       {components.slice(0,7).map(x=><div className="pd-newcomer-entry" key={x.id}>
         <strong>{x.title}</strong><span>{kinds[x.kind]||x.kind} · {x.file_count} files</span></div>)}
     </article>
     <article><Network size={18}/><h4>Frameworks and scripts</h4>
       <p>Declared package information. These are configuration clues, not verified running services.</p>
       {frameworks.length>0&&<div className="pd-newcomer-tags">{frameworks.map(x=><span key={x}>{x}</span>)}</div>}
       {scripts.length>0&&<p>Available package scripts: {scripts.join(", ")}.</p>}
       {!frameworks.length&&!scripts.length&&<p>No supported package scripts or frameworks were found in sampled manifests.</p>}
       {packages.slice(0,4).map(item=><a key={item.id}
         href={githubFile(repository,branch,item.evidence[0].path,item.evidence[0].line)}
         target="_blank" rel="noreferrer">{item.evidence[0].path} <ExternalLink size={12}/></a>)}
     </article>
     <article><Database size={18}/><h4>Data and infrastructure</h4>
       <p>{services.length} Compose services declared. A database node is shown only when configuration evidence exists.</p>
       {system.nodes.filter(x=>["database","container","infrastructure","declared_service"].includes(x.kind))
         .slice(0,7).map(x=><a key={x.id}
           href={githubFile(repository,branch,x.evidence[0].path,x.evidence[0].line)}
           target="_blank" rel="noreferrer">{x.title} <span>({x.kind})</span> <ExternalLink size={12}/></a>)}
     </article>
     <article><GitBranch size={18}/><h4>Understanding source relationships</h4>
       <p>Observed source links are directed import relationships—not proof of API calls or runtime data movement.</p>
       {notes.map((note,index)=><p key={index}>{note}</p>)}
     </article>
   </div>
   <p className="pd-newcomer-limit">The analysis is bounded: {system.coverage.tracked_paths_considered} tracked paths considered,
     {" "}{system.coverage.resolved_imports} source imports found.
     {system.coverage.capped?" Some nodes/edges were omitted by safety caps.":""}
     {" "}Inspect source evidence in the diagram below to verify each claim.</p>
 </section>;
}
