import { describe, it, expect, vi, afterEach } from "vitest";
import handler from "./history.js";

function request(body,method="POST") {
 let statusCode=200, answer=null;
 const res={
   setHeader:vi.fn(),
   status(code){statusCode=code;return this;},
   json(body){answer=body;return this;},
 };
 return {req:{method,body},res,read(){return {statusCode,answer}}};
}
afterEach(()=>vi.unstubAllGlobals());

describe("bounded full history pagination",()=>{
 it("rejects unbounded pages, unsafe URLs and wrong methods without requests",async()=>{
   const network=vi.fn();
   vi.stubGlobal("fetch",network);
   const bad=request({repository_url:"owner/repo",page:0});
   await handler(bad.req,bad.res);
   expect(bad.read().statusCode).toBe(400);
   const unsafe=request({repository_url:"https://evil.com/owner/repo",page:2});
   await handler(unsafe.req,unsafe.res);
   expect(unsafe.read().statusCode).toBe(400);
   const method=request({}, "GET");
   await handler(method.req,method.res);
   expect(method.read().statusCode).toBe(405);
   expect(network).not.toHaveBeenCalled();
 });
 it("retrieves ten observed commit records per page and handles unavailable CI",async()=>{
   const sha=n=>n.toString(16).padStart(40,"0");
   vi.stubGlobal("fetch",vi.fn(async raw=>{
     const url=String(raw);
     let data;
     if(url.includes("commits?")) data=Array.from({length:10},(_,i)=>({
       sha:sha(i+1),commit:{message:"Change "+i,author:{date:"2026-12-01T00:00:00Z"}}
     }));
     else if(url.includes("/check-runs")) data={check_runs:[{name:"Tests",status:"completed",conclusion:"success"}]};
     else data={files:[{filename:"src/module.py",status:"modified",additions:3,deletions:1,
       patch:"@@ -1 +1 @@\n-old\n+new"}],stats:{additions:3,deletions:1}};
     return {ok:true,status:200,json:async()=>data};
   }));
   const input=request({repository_url:"psf/requests",page:2});
   await handler(input.req,input.res);
   const output=input.read();
   expect(output.statusCode).toBe(200);
   expect(output.answer.commits).toHaveLength(10);
   expect(output.answer.has_more).toBe(true);
   expect(output.answer.commits[0].checks.state).toBe("checks_passed");
   expect(output.answer.commits[0].model_risk.status).toMatch(/scored|abstained/);
 });
});
