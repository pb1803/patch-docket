import { describe,it,expect } from "vitest";
import { architectureModel,parseComposeServices,parseNodeManifest,componentForPath } from "./architecture-model.mjs";

describe("evidence-first system architecture",()=>{
  const paths=["web/package.json","web/src/App.tsx","api/main.py",
    "api/db.py","docker-compose.yml","README.md"];
  const compose="services:\n  web:\n    build: ./web\n    depends_on:\n      - api\n  api:\n    build: ./api\n";
  it("uses actual manifest and source evidence",()=>{
    const report=architectureModel(paths,[{from:"web/src/App.tsx",to:"api/main.py",evidence_line:12}],{
      "web/package.json":'{"name":"my-ui","scripts":{"build":"vite build"},"dependencies":{"react":"18"}}',
      "docker-compose.yml":compose
    });
    expect(report.nodes.some(n=>n.kind==="frontend"&&n.title==="web")).toBe(true);
    const edge=report.edges.find(e=>e.kind==="static_import");
    expect(edge?.evidence).toEqual([{path:"web/src/App.tsx",line:12,method:"static_import"}]);
    expect(report.nodes.some(n=>n.title==="my-ui")).toBe(false);
    expect(report.nodes.find(n=>n.id==="manifest:web/package.json")?.description).toContain("my-ui");
    expect(report.edges.find(e=>e.kind==="declared_service_dependency")?.to).toContain(":api");
    expect(report.interpretation).toContain("Not a verified runtime architecture");
  });
  it("does not invent service interactions",()=>{
    const report=architectureModel(paths,[],{});
    expect(report.edges.every(e=>e.kind==="contains_manifest")).toBe(true);
    expect(report.coverage.manifest_bodies_read).toBe(0);
  });
  it("draws API route declarations only when source evidence exists",()=>{
    const report=architectureModel(["api/main.py"],[],{},[
      {path:"api/main.py",method:"GET",route:"/items",evidence_line:8}
    ]);
    expect(report.nodes.some(n=>n.kind==="route"&&n.title==="GET /items")).toBe(true);
    expect(report.edges.find(e=>e.kind==="declares_route")?.evidence[0]).toEqual({
      path:"api/main.py",line:8,method:"route_declaration"
    });
    expect(architectureModel(["api/main.py"],[],{}).nodes.some(n=>n.kind==="route")).toBe(false);
  });
  it("groups real monorepo applications separately",()=>{
    expect(componentForPath("apps/web/src/App.tsx")).toBe("apps/web");
    expect(componentForPath("apps/api/src/main.py")).toBe("apps/api");
    const result=architectureModel([
      "apps/web/package.json","apps/web/src/App.tsx",
      "apps/api/pyproject.toml","apps/api/src/main.py",
    ],[{from:"apps/web/src/App.tsx",to:"apps/api/src/main.py",evidence_line:22}],{});
    expect(result.nodes.some(n=>n.id==="component:apps/web")).toBe(true);
    expect(result.nodes.some(n=>n.id==="component:apps/api")).toBe(true);
    expect(result.edges.find(e=>e.kind==="static_import")?.evidence[0].line).toBe(22);
  });
  it("conservatively parses declared dependencies",()=>{
    const services=parseComposeServices("compose.yml",compose);
    expect(services[0].depends_on[0].name).toBe("api");
    expect(parseNodeManifest("package.json","not-json")).toBeNull();
  });
});
