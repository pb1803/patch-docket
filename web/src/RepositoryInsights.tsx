import { useMemo } from "react";
import { Activity, AlertTriangle, CircleCheck, HelpCircle, GitCommitHorizontal } from "lucide-react";
type CommitEvidence={sha:string;short_sha:string;message:string;date:string|null;
 stats:{additions:number;deletions:number;files_changed:number};
 checks?:{state:string}};
type CiSummary={failed:number;passed:number;pending:number;unverified:number;checked_commits:number;verdict:string;explanation:string};
type Language={name:string;files:number};
export default function RepositoryInsights({commits,languages,ci}:{
 commits:CommitEvidence[];languages:Language[];ci?:CiSummary
}) {
 const checks=useMemo(()=>{
   const counts={passed:0,failed:0,pending:0,unknown:0};
   for(const commit of commits){
     const state=commit.checks?.state;
     if(state==="checks_passed")counts.passed++;
     else if(state==="failing_checks_observed")counts.failed++;
     else if(state==="pending")counts.pending++;
     else counts.unknown++;
   }
   return counts;
 },[commits]);
 const totalLang=languages.reduce((n,x)=>n+x.files,0);
 const recent=[...commits].slice(0,12).reverse();
 const maxChurn=Math.max(1,...recent.map(c=>c.stats.additions+c.stats.deletions));
 return <section className="pd-insights" aria-label="Repository activity and CI evidence">
   <div className="pd-insights-heading"><div><span className="pd-eyebrow">PROJECT SIGNALS</span><h3>Evidence at a glance</h3></div>
     <p>Observed GitHub metadata — not a quality certification.</p></div>
   <div className="pd-ci-summary">
     <div><CircleCheck size={17}/><strong>{checks.passed}</strong><span>Checks passed</span></div>
     <div><AlertTriangle size={17}/><strong>{checks.failed}</strong><span>Failing checks</span></div>
     <div><Activity size={17}/><strong>{checks.pending}</strong><span>Pending</span></div>
     <div><HelpCircle size={17}/><strong>{checks.unknown}</strong><span>Missing / unavailable</span></div>
   </div>
   <div className="pd-insights-grid">
     <article>
       <h4><GitCommitHorizontal size={16}/> Commit change size</h4>
       <p>Added and removed lines in each sampled commit, oldest on the left. Larger patches warrant attention, not an automatic failure verdict.</p>
       <div className="pd-churn-chart" role="img" aria-label={"Change size across "+recent.length+" sampled commits"}>
         {recent.map(item=>{
           const total=item.stats.additions+item.stats.deletions;
           const height=Math.max(4,Math.round(total/maxChurn*100));
           return <div className="pd-churn-column" key={item.sha}
             title={item.short_sha+": "+total+" changed lines"}>
             <div className="pd-churn-bar" style={{height:height+"%"}}/>
             <span>{item.short_sha.slice(0,4)}</span>
           </div>;
         })}
       </div>
     </article>
     <article>
       <h4>Language composition</h4>
       <p>Approximate distribution of tracked source files by extension, not a line-of-code breakdown.</p>
       <div className="pd-language-chart">
         {languages.slice(0,6).map((lang,i)=><div key={lang.name} className="pd-language-row">
           <div><strong>{lang.name}</strong><span>{lang.files} files</span></div>
           <div className="pd-language-track"><span style={{width:(totalLang?lang.files/totalLang*100:0)+"%",
             background:["#4c62c6","#7891db","#8697b6","#72aab5","#c9a2dd","#a7b3cd"][i]}}/></div>
         </div>)}
         {!languages.length&&<p>Language evidence unavailable for this repository.</p>}
       </div>
     </article>
   </div>
   <p className="pd-insights-disclaimer">{ci?.explanation||"Release readiness has not been verified."} The sample may omit older changes and inaccessible CI checks.</p>
 </section>;
}
