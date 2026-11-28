"use client";
import {useEffect,useState,useRef} from "react";
import {Code2,Download,RefreshCw,ShieldCheck,Upload} from "lucide-react";
import type {Source} from "../lib/model";

type Case={input:unknown;expected:unknown;actual:unknown};
type Review={verdict:string;counterexamples:Case[];evidence?:{method?:string;solver_status?:string;sample_count?:number;reason?:string;formal_scope?:string;samples?:Case[]}};
type Unit={unit_id:string;files:string[];state:string;review_status:string;revision:number;proposal_id?:string;reason?:string;review_history:{report:Review;repair_status?:string}[]};
type Run={run_id:string;status:string;units:Unit[];review_counts:Record<string,number>;deployment_allowed:boolean};
type Artifact={python_code:string;status:string;evidence:{model:string;python_sha256:string}};
type Assessment={partitions:{partition_id:string;paths:string[];chunks:number}[];blocked_components:{paths:string[];reason:string}[];files:number;lines:number};
const root="/api/live/";
const key="legacylift-live-run";
async function request<T>(path:string,init?:RequestInit):Promise<T>{
 const res=await fetch(root+path,{cache:"no-store",...init});
 if(!res.ok){let message="Request failed ("+res.status+")";try{const d=await res.json();message=typeof d.detail==="string"?d.detail:JSON.stringify(d.detail??d)}catch{}throw new Error(message)}
 return res.json() as Promise<T>;
}
const post=(data:unknown):RequestInit=>({method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
function saveBlob(blob:Blob,name:string){const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
export default function LiveWorkflow({files,section}:{files:Source[];section:string}){
 const [runId,setRunId]=useState(""),[run,setRun]=useState<Run|null>(null),[consent,setConsent]=useState(false),[busy,setBusy]=useState(""),[error,setError]=useState("");
 const [zip,setZip]=useState<File|null>(null),[assessment,setAssessment]=useState<Assessment|null>(null),[partition,setPartition]=useState("");
 const [selected,setSelected]=useState(""),[artifact,setArtifact]=useState<Artifact|null>(null),[source,setSource]=useState("");
 const [auto,setAuto]=useState(true);
 const zipInput=useRef<HTMLInputElement>(null), generation=useRef(false);
 const eligible=files.filter(f=>/\.(cbl|cob|cpy)$/i.test(f.name));
 useEffect(()=>{try{setRunId(sessionStorage.getItem(key)||"")}catch{}},[]);
 useEffect(()=>{
   if(!runId)return;
   let stopped=false;let timer:ReturnType<typeof setTimeout>;
   async function poll(){
     try{
       const view=await request<Run>("runs/"+runId+"/review");
       if(stopped)return;setRun(view);
       if(auto&&view.units.some(u=>u.review_status==="awaiting_assurance")){
         setBusy("Independent verification in progress");
         await request("verify-run/"+runId,{method:"POST"});
         if(!stopped)setError("");
       }
     }catch(e){if(!stopped)setError(e instanceof Error?e.message:"Backend unavailable")}
     finally{if(!stopped){if(!generation.current)setBusy("");timer=setTimeout(poll,3000)}}
   }
   void poll();return()=>{stopped=true;clearTimeout(timer)};
 },[runId,auto]);
 const unit=run?.units.find(u=>u.unit_id===selected)??run?.units.find(u=>u.proposal_id);
 const pid=unit?.proposal_id;
 useEffect(()=>{let active=true;setArtifact(null);if(pid)request<Artifact>("proposals/"+pid).then(a=>{if(active)setArtifact(a)}).catch(e=>{if(active)setError(String(e))});return()=>{active=false}},[pid]);
 useEffect(()=>{
   let active=true;setSource("");
   if(runId&&unit)request<{files:Record<string,string>}>("runs/"+runId+"/units/"+unit.unit_id+"/source")
      .then(s=>{if(active)setSource(Object.values(s.files).join("\n\n"))})
      .catch(e=>{if(active)setError(String(e))});
   return()=>{active=false};
 },[runId,unit?.unit_id]);
 function resetView(id:string){setRun(null);setArtifact(null);setSelected("");setRunId(id);try{sessionStorage.setItem(key,id)}catch{}}
 async function start(){
   if(!consent||generation.current)return;
   generation.current=true;setError("");setBusy("Indexing source with semantic embeddings");
   try{
     let repo:{repository_id:string};
     if(zip&&assessment&&partition){
       repo=await request("repositories/index-zip?partition_id="+partition+"&consent=true",{method:"POST",headers:{"Content-Type":"application/zip"},body:zip});
     }else{
       if(!eligible.length)throw Error("Upload at least one COBOL source file in Workspace");
       repo=await request("repositories",post({files:Object.fromEntries(eligible.map(f=>[f.name,f.text])),consent:true}));
     }
     setBusy("Submitting modernization jobs");
     const result=await request<Run>("repositories/"+repo.repository_id+"/runs",post({request_id:crypto.randomUUID(),query:"Modernize business logic preserving behavior",consent_to_send_source:true}));
     resetView(result.run_id);setRun(result);
   }catch(e){setError(e instanceof Error?e.message:"Modernization failed")}finally{generation.current=false;setBusy("")}
 }
 async function assess(file:File){
   if(generation.current)return;
   if(!file.name.toLowerCase().endsWith(".zip")){setError("Select a ZIP archive");return}
   generation.current=true;setZip(file);setAssessment(null);setPartition("");setBusy("Analyzing ZIP dependencies");setError("");
   try{const a=await request<Assessment>("repositories/assess-zip",{method:"POST",headers:{"Content-Type":"application/zip"},body:file});setAssessment(a);setPartition(a.partitions[0]?.partition_id??"")}
   catch(e){setError(String(e))}finally{generation.current=false;setBusy("")}
 }
 async function download(kind:"bundle"|"passport"){
   setError("");try{const r=await fetch(root+"runs/"+runId+"/"+kind);if(!r.ok)throw Error(await r.text());saveBlob(await r.blob(),kind==="bundle"?"modernized-candidate.zip":"migration-passport.json")}catch(e){setError(String(e))}
 }
 return <div className="panel live-workflow">
   <div className="bar"><div><div className="eyebrow">LIVE ENGINE / COBOL → PYTHON</div><h2>Modernize & verify</h2></div><ShieldCheck size={24}/></div>
   <p>Real local inference, source-bound assurance, bounded repair and candidate export. Unsupported verification is reported as inconclusive. No deployment approval.</p>
   {(section==="workspace"||section==="studio")&&<>
     <div className="live-upload" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();const f=e.dataTransfer.files[0];if(f)void assess(f)}}>
       <Upload size={20}/><div><strong>{zip?.name??"Upload a repository ZIP"}</strong><p>Or use {eligible.length} COBOL source file(s) already imported in Workspace.</p></div>
       <button disabled={!!busy} onClick={()=>zipInput.current?.click()}>Choose ZIP</button>
       <input ref={zipInput} hidden type="file" accept=".zip" onChange={e=>{const f=e.target.files?.[0];if(f)void assess(f);e.target.value=""}}/>
       {zip&&<button disabled={!!busy} onClick={()=>{setZip(null);setAssessment(null);setPartition("")}}>Use files instead</button>}
     </div>
     {assessment&&<div className="notice">{assessment.files} files · {assessment.lines} lines · {assessment.partitions.length} eligible partitions · {assessment.blocked_components.length} blocked components
       <select aria-label="Select repository partition" value={partition} onChange={e=>setPartition(e.target.value)}>{assessment.partitions.map((p,i)=><option key={p.partition_id} value={p.partition_id}>Partition {i+1} · {p.paths.length} files</option>)}</select>
       {assessment.blocked_components.map((p,i)=><p key={i}>{p.reason}: {p.paths.join(", ")}</p>)}</div>}
     <label className="live-check"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/> I consent to sending synthetic source to the configured model and storing proposals.</label>
     <button className="primary" disabled={!consent||!!busy||(zip?!partition:!eligible.length)} onClick={()=>void start()}><Code2 size={17}/> Modernize {zip?"selected partition":"source files"}</button>
   </>}
   <div className="live-actions"><label className="live-check"><input type="checkbox" checked={auto} onChange={e=>setAuto(e.target.checked)}/> Automatically verify and recheck repairs while this page is open</label>
     {runId&&<button disabled={!!busy} onClick={async()=>{setBusy("Independent verification in progress");setError("");try{await request("verify-run/"+runId,{method:"POST"});setRun(await request<Run>("runs/"+runId+"/review"))}catch(e){setError(String(e))}finally{setBusy("")}}}><RefreshCw size={15}/> Verify now</button>}</div>
   {busy&&<p role="status" className="notice">{busy}…</p>}{error&&<p role="alert" className="notice">{error}</p>}
   {!run&&<p>No active run loaded. Start from Project Workspace or Modernization Studio.</p>}
   {run&&<>
     <div className="stats"><div className="panel"><small>GENERATION</small><h3>{run.status}</h3></div><div className="panel"><small>GENERATED</small><h2>{run.units.filter(u=>u.state==="generated").length}/{run.units.length}</h2></div><div className="panel"><small>ASSURANCE PASS REPORTS</small><h2>{run.review_counts.assurance_pass_reported??0}</h2></div></div>
     <small>Run ID: {run.run_id}</small>
     <div className="scroll"><table><thead><tr><th>Source</th><th>Generation</th><th>Assurance</th><th>Revision</th></tr></thead><tbody>{run.units.map(u=><tr key={u.unit_id}><td><button className="link" onClick={()=>setSelected(u.unit_id)}>{u.files.join(", ")}</button></td><td>{u.state}{u.reason?" · "+u.reason:""}</td><td><span className="pill" data-status={u.review_status==="assurance_pass_reported"?"pass":u.review_status.includes("failed")?"fail":"pending"}>{u.review_status}</span></td><td>{u.revision}</td></tr>)}</tbody></table></div>
     {unit&&<div className="panel"><h3>{unit.files.join(", ")} · latest proposal</h3>
       {artifact&&<><small>Model: {artifact.evidence.model} · proposal {artifact.status}</small><div className="live-code">{source&&<div><small>ORIGINAL COBOL</small><pre>{source}</pre></div>}<div><small>AI-GENERATED PYTHON</small><pre>{artifact.python_code}</pre></div></div><button onClick={()=>saveBlob(new Blob([artifact.python_code],{type:"text/plain"}),unit.files[0].replace(/\.[^.]+$/,".py"))}><Download size={15}/> Download Python</button></>}
       {unit.review_history.map((h,i)=><div key={i} className="notice"><strong>Revision {i} · {h.report.verdict}</strong><p>{h.report.evidence?.method??h.report.evidence?.reason??"External report"}</p><p>Solver: {h.report.evidence?.solver_status??"Not applicable"} · Samples: {h.report.evidence?.sample_count??"Not reported"}</p><p>{h.report.evidence?.formal_scope}</p>{h.report.counterexamples.length>0&&<pre>{JSON.stringify(h.report.counterexamples,null,2)}</pre>}{h.report.evidence?.samples&&<details><summary>Actual comparison evidence</summary><pre>{JSON.stringify(h.report.evidence.samples,null,2)}</pre></details>}{h.repair_status&&<p>Repair: {h.repair_status}</p>}</div>)}
     </div>}
     <div className="live-actions"><button disabled={run.status!=="proposals_ready"||!!run.review_counts.repair_pending} onClick={()=>void download("bundle")}><Download size={15}/> Candidate ZIP</button><button onClick={()=>void download("passport")}><Download size={15}/> Migration Passport</button></div>
     <div className="notice">Deployment blocked. Reported pass applies only to the stated verifier scope; data migration, security and production reliability are separate.</div>
   </>}
 </div>
}
