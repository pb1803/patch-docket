/** Page-by-page public GitHub history (not a pretend one-shot full scan).
 *  Each user action fetches a bounded page of 10 commits. No credentials,
 *  source code, or arbitrary URLs are accepted from the browser.
 */
import model from "../../model/risk_v1.json" with { type: "json" };
import { portableScore } from "../model/scorer.mjs";
import { priority, commitFeatures } from "./analyze.js";

const MAX_PAGE = 1000;
function parseRepo(input) {
  let raw=String(input||"").trim();
  if(raw.startsWith("https://")) {
    const url=new URL(raw);
    if(!["github.com","www.github.com"].includes(url.hostname)||url.port||url.search||url.hash||url.username||url.password)
      throw Error("Public GitHub repository roots only");
    raw=url.pathname.replace(/^\/|\/$/g,"");
  }
  const parts=raw.split("/");
  if(parts.length!==2||parts.some(x=>! /^[A-Za-z0-9_.-]{1,100}$/.test(x)||x==="."||x===".."))
    throw Error("Enter owner/repository");
  return parts;
}
async function request(slug,pathname,params="") {
  const token=process.env.GITHUB_TOKEN||process.env.PATCH_DOCKET_GITHUB_TOKEN;
  const headers={"Accept":"application/vnd.github+json","User-Agent":"patch-docket-history"};
  if(token) headers.Authorization="Bearer "+token;
  const response=await fetch("https://api.github.com/repos/"+slug+"/"+pathname+params,{
    headers,redirect:"error",signal:AbortSignal.timeout(9500)});
  if(!response.ok) {
    const err=Error(response.status===403||response.status===429?
      "GitHub API budget reached. Retry after rate limits reset.":"GitHub returned "+response.status);
    err.status=response.status===403?429:response.status;
    throw err;
  }
  return response.json();
}
async function commitEvidence(slug,item) {
  if(!/^[a-f0-9]{40}$/.test(item.sha||""))return null;
  const sha=item.sha;
  const [diff,checks]=await Promise.all([
    request(slug,"commits/"+sha),
    request(slug,"commits/"+sha+"/check-runs","?per_page=50").catch(()=>null),
  ]);
  const rawFiles=Array.isArray(diff.files)?diff.files:[];
  const stats=diff.stats||{};
  let ci=Array.isArray(checks?.check_runs)?checks.check_runs:[];
  let legacyState=null;
  if(!ci.length){
    try{
      const status=await request(slug,"commits/"+sha+"/status");
      if(Array.isArray(status.statuses)&&status.statuses.length){
        ci=status.statuses.slice(0,50).map(x=>({
          name:x.context,status:x.state==="pending"?"in_progress":"completed",
          conclusion:x.state==="success"?"success":x.state==="failure"||x.state==="error"?"failure":null,
          html_url:x.target_url
        }));
        legacyState=status.state;
      }
    }catch{ /* not all repos expose legacy commit statuses */ }
  }
  const hasFailures=ci.some(x=>["failure","timed_out","cancelled","action_required"].includes(x.conclusion));
  const state=!checks&&!legacyState?"unavailable":!ci.length?"no_checks_reported":hasFailures?"failing_checks_observed":
    ci.some(x=>x.status!=="completed")?"pending":
    ci.every(x=>["success","neutral","skipped"].includes(x.conclusion))?"checks_passed":"unknown";
  let modelRisk={status:"abstained",reason:"Incomplete GitHub diff; missing features"};
  const features=commitFeatures(rawFiles);
  if(features) {
    try{modelRisk={status:"scored",...portableScore(model,features)};}
    catch(e){modelRisk={status:"abstained",reason:String(e.message||e)};}
  }
  const [owner,repo]=slug.split("/");
  return {
    sha,short_sha:sha.slice(0,7),
    message:String(item.commit?.message||"").split("\n")[0].slice(0,180),
    date:item.commit?.author?.date||null,
    url:"https://github.com/"+owner+"/"+repo+"/commit/"+sha,
    stats:{additions:stats.additions||0,deletions:stats.deletions||0,files_changed:rawFiles.length},
    review:priority(rawFiles,stats),
    model_risk:modelRisk,ci_status:state,
    checks:{state,checks:ci.slice(0,50).map(x=>({name:x.name,status:x.status,conclusion:x.conclusion,url:x.html_url})),
      note:"Observed GitHub check-runs; this service does not run project code."}
  };
}
export default async function handler(req,res){
  res.setHeader("Cache-Control","no-store");
  if(req.method!=="POST")return res.status(405).json({detail:"Use POST"});
  try {
    const [owner,repo]=parseRepo(req.body?.repository_url);
    const page=Number(req.body?.page);
    if(!Number.isInteger(page)||page<2||page>MAX_PAGE)
      return res.status(400).json({detail:"Page must be an integer between 2 and 1000."});
    const slug=encodeURIComponent(owner)+"/"+encodeURIComponent(repo);
    const items=await request(slug,"commits","?per_page=10&page="+page);
    if(!Array.isArray(items))throw Error("Unexpected GitHub history response");
    const commits=[];
    for(let offset=0;offset<items.length;offset+=3){
      const batch=await Promise.all(items.slice(offset,offset+3).map(item=>commitEvidence(slug,item)));
      commits.push(...batch.filter(Boolean));
    }
    return res.status(200).json({repository:owner+"/"+repo,page,commits,
      has_more:items.length===10 && page<MAX_PAGE,
      scope:"Incremental history pages; actual CI checks and weak-label model scores are not verified defects."});
  } catch(error){
    return res.status(error.status||400).json({detail:String(error.message||"GitHub history unavailable")});
  }
}
