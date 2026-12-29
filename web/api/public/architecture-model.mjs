/**
 * Evidence-first architecture extraction.
 *
 * Distinguishes observed file imports from declared infrastructure and
 * manifest facts. All nodes/edges carry actual tracked source references.
 * Never invent runtime traffic, database access or a deployed service.
 */
const FILE_TYPES = [
  [/^schema\.prisma$/i, "database", "Prisma database schema"],
  [/^alembic\.ini$/i, "database", "Database migration configuration"],
  [/^supabase\.config\.toml$/i, "infrastructure", "Supabase configuration"],
  [/^dockerfile$/i, "container", "Docker build specification"],
  [/^(docker-)?compose\.(ya?ml)$/i, "infrastructure", "Compose deployment definition"],
  [/^package\.json$/i, "package", "Node package manifest"],
  [/^pyproject\.toml$/i, "package", "Python package manifest"],
  [/^go\.mod$/i, "package", "Go module manifest"],
  [/^cargo\.toml$/i, "package", "Rust crate manifest"],
  [/^requirements[^/]*\.txt$/i, "package", "Python dependency manifest"],
  [/^vercel\.json$/i, "infrastructure", "Vercel configuration"],
];
const TYPE_RULES = [
  [/(^|\/)(web|frontend|client|app|pages|components)(\/|$)/i, "frontend"],
  [/(^|\/)(api|backend|server|routes|controllers)(\/|$)/i, "api"],
  [/(^|\/)(workers?|queues?|jobs?)(\/|$)/i, "worker"],
  [/(^|\/)(db|database|migrations?|prisma)(\/|$)/i, "database"],
  [/(^|\/)(infra|deploy|\.github)(\/|$)/i, "infrastructure"],
  [/(^|\/)(tests?|__tests__)(\/|$)/i, "tests"],
];
const MAX_NODES = 100;
const MAX_LINKS = 180;
const manifestName = path => path.split("/").pop().toLowerCase();
const category = path => {
  const kind = TYPE_RULES.find(([rx]) => rx.test(path));
  return kind ? kind[1] : "module";
};
const evidence = (path,line=1,method="tracked_path") => ({path,line,method});
const safeId = name => "component:" + name;
export function componentForPath(path){
  const parts=path.split("/");
  if(parts.length===1)return "(root)";
  if(["apps","packages","services","projects","workspaces","modules"].includes(parts[0])&&parts.length>=3)
    return parts[0]+"/"+parts[1];
  if(parts[0]==="src"&&parts.length>=3&&
    ["api","server","backend","frontend","client","ui","web","workers","jobs","database"].includes(parts[1]))
    return "src/"+parts[1];
  if(parts[0]==="web"&&parts.length>=3&&parts[1]==="api")return "web/api";
  return parts[0];
}
function unique(items, key) {
  const keys = new Set();
  return items.filter(item => {const k=key(item);if(keys.has(k)) return false;keys.add(k);return true;});
}
function parseComposeServices(path, text) {
  // Conservative YAML extraction: only explicitly indented service names
  // under top-level services, with no inference about networks or traffic.
  const lines = String(text).split(/\r?\n/);
  let inside = false, service = null;
  const results = [];
  for (let i=0;i<lines.length;i++) {
    const line=lines[i];
    if (/^services:\s*(?:#.*)?$/.test(line)) {inside=true; service=null;continue;}
    if (inside && /^[A-Za-z][\w-]*:/.test(line)) {inside=false; service=null;}
    if (!inside) continue;
    const match=/^  ([A-Za-z0-9_.-]+):(?:\s*#.*)?\s*$/.exec(line);
    if(match) {
      service = {name: match[1], path, line:i+1, depends_on:[]};
      results.push(service);
      continue;
    }
    if(service && /^    depends_on:\s*(?:#.*)?$/.test(line)) {
      for(let j=i+1;j<lines.length && /^      / .test(lines[j]);j++){
        const dep=/^      (?:-\s+)?([A-Za-z0-9_.-]+)(?::|\s*$)/.exec(lines[j]);
        if(dep) service.depends_on.push({name:dep[1],line:j+1});
      }
    }
  }
  return results;
}
function parseNodeManifest(path, text) {
  try {
    const data=JSON.parse(text);
    if(!data || typeof data!=="object" || Array.isArray(data)) return null;
    const dependencies = Object.keys({...data.dependencies, ...data.devDependencies}).slice(0,40);
    return {
      path, name:typeof data.name==="string"?data.name:path.split("/").slice(0,-1).join("/")||"(root)",
      scripts:Object.keys(data.scripts||{}).slice(0,20),
      dependencies,
      frameworks:dependencies.filter(name=>["next","react","vue","express","fastify","nestjs","@nestjs/core","vite","prisma","@prisma/client"].includes(name)).slice(0,12),
    };
  } catch {return null;}
}
export function architectureModel(paths, relations=[], manifestBodies={}, routes=[]) {
  const tracked = [...new Set(paths)].filter(p=>typeof p==="string" && p.length<512).slice(0,3000);
  const groups=new Map();
  for(const path of tracked){
    const folder = componentForPath(path);
    const current=groups.get(folder)||[];
    current.push(path);groups.set(folder,current);
  }
  const nodes=[];
  const edges=[];
  for(const [folder,files] of [...groups].sort((a,b)=>b[1].length-a[1].length).slice(0,45)) {
    const representative=files.find(p=>/(package\.json|pyproject\.toml|go\.mod|cargo\.toml|dockerfile)$/i.test(p))||files[0];
    const path=folder==="(root)"?representative:folder;
    nodes.push({
      id:safeId(folder),title:folder,kind:category(folder==="(root)"?representative:folder),
      description:folder==="(root)"?"Repository root and configuration":"Tracked source directory",
      file_count:files.length, evidence:[evidence(representative)],
      confidence:"observed", layer:"component"
    });
  }
  for(const path of tracked) {
    const match=FILE_TYPES.find(([rx])=>rx.test(manifestName(path)));
    if(!match) continue;
    const id="manifest:"+path;
    nodes.push({id,title:manifestName(path),kind:match[1],description:match[2],
      file_count:1,evidence:[evidence(path)],confidence:"observed",layer:"manifest"});
    const owner=componentForPath(path);
    if(groups.has(owner)) edges.push({
      id:"contains:"+owner+":"+path,from:safeId(owner),to:id,kind:"contains_manifest",
      confidence:"observed",evidence:[evidence(path)],
    });
    if(manifestName(path)==="package.json" && manifestBodies[path]){
      const pkg=parseNodeManifest(path,manifestBodies[path]);
      if(pkg){
        nodes[nodes.length-1].description="Node package "+pkg.name;
        nodes[nodes.length-1].scripts=pkg.scripts;
        nodes[nodes.length-1].declared_dependencies=pkg.dependencies;
        nodes[nodes.length-1].frameworks=pkg.frameworks;
      }
    }
  }
  for(const [path,body] of Object.entries(manifestBodies)){
    if(!/(^|\/)(?:docker-)?compose\.ya?ml$/i.test(path)) continue;
    const services=parseComposeServices(path,body);
    for(const service of services){
      const id="service:"+path+":"+service.name;
      nodes.push({id,title:service.name,kind:"declared_service",
        description:"Service declared in Compose; runtime state not checked",
        file_count:0,confidence:"observed",layer:"service",evidence:[evidence(path,service.line,"compose_declaration")]});
      for(const dep of service.depends_on) edges.push({
        id:"compose:"+id+":"+dep.name,from:id,to:"service:"+path+":"+dep.name,
        kind:"declared_service_dependency",confidence:"observed",
        evidence:[evidence(path,dep.line,"compose_depends_on")]
      });
    }
  }
  for(const route of routes.slice(0,24)){
    if(!route || !tracked.includes(route.path) ||
       !/^(GET|POST|PUT|PATCH|DELETE)$/.test(route.method) ||
       !/^\/[a-zA-Z0-9_/:{}.-]{0,120}$/.test(route.route))continue;
    const id="route:"+route.method+":"+route.path+":"+route.route;
    const parent=componentForPath(route.path);
    nodes.push({id,title:route.method+" "+route.route,kind:"route",
      description:"Route declaration syntax observed; runtime registration unverified",
      file_count:0,confidence:"observed_syntax",layer:"route",
      evidence:[evidence(route.path,route.evidence_line,"route_declaration")]});
    edges.push({id:"route-parent:"+id,from:safeId(parent),to:id,
      kind:"declares_route",confidence:"observed_syntax",
      evidence:[evidence(route.path,route.evidence_line,"route_declaration")]});
  }
  // Imports are file-level source evidence. Aggregate to component level only
  // when they connect distinct directories, avoiding fake runtime links.
  for(const rel of relations){
    if(!rel || typeof rel.from!=="string" || typeof rel.to!=="string")continue;
    const from=componentForPath(rel.from);
    const to=componentForPath(rel.to);
    if(from!==to && groups.has(from) && groups.has(to))edges.push({
      id:"import:"+rel.from+":"+rel.to,from:safeId(from),to:safeId(to),
      kind:"static_import",confidence:"observed",
      evidence:[evidence(rel.from,rel.evidence_line||1,"static_import")],
      source_file:rel.from,target_file:rel.to,
    });
  }
  const outputNodes=unique(nodes,n=>n.id).slice(0,MAX_NODES);
  const valid=new Set(outputNodes.map(n=>n.id));
  const outputEdges=unique(edges,e=>e.from+":"+e.to+":"+e.kind)
    .filter(e=>valid.has(e.from)&&valid.has(e.to))
    .slice(0,MAX_LINKS);
  return {
    schema_version:"2.0", nodes:outputNodes, edges:outputEdges,
    coverage: {
      tracked_paths_considered:tracked.length,
      manifest_bodies_read:Object.keys(manifestBodies).length,
      resolved_imports:relations.length,
      observed_route_declarations:routes.length,
      total_components:groups.size,
      displayed_nodes:outputNodes.length,
      displayed_edges:outputEdges.length,
      capped:groups.size>45||nodes.length>MAX_NODES||edges.length>MAX_LINKS,
    },
    interpretation:"Evidence-backed components and declared/source relationships. Not a verified runtime architecture.",
    limitations:["Path-based component roles are labeled by convention, not proven runtime services.",
      "Only explicit imports and Compose depends_on create cross-component links.",
      "Source and manifests are sampled or capped; absence of a link is not evidence of independence."]
  };
}
export {parseComposeServices,parseNodeManifest};
