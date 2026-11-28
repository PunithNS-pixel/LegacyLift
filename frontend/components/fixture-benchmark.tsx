"use client";
import {useState} from "react";
type Result={module:string;name:string;status:string;execution_mode?:string;duration_seconds?:number;details?:unknown};
type Report={status:string;verification_id:string;scope:string;modules:Result[];limitations:string[];summary:Record<string,number>};
export default function FixtureBenchmark(){
 const [report,setReport]=useState<Report|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("");
 async function run(){
  setBusy(true);setError("");
  try{const r=await fetch("/api/live/fixture-benchmark",{method:"POST"});
   if(!r.ok)throw Error(await r.text());setReport(await r.json());
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 return <section className="panel live-workflow">
  <div className="eyebrow">SEPARATE CONTROLLED BENCHMARK</div><h2>Assurance research suite</h2>
  <p>Run the team's original fixture-based differential, formal, invariant and mutation checks. Reliability uses saved evidence. These are not results for your uploaded proposal.</p>
  <button className="primary" disabled={busy} onClick={()=>void run()}>{busy?"Running controlled benchmark…":"Run assurance benchmark"}</button>
  {error&&<div role="alert" className="notice">{error}</div>}
  {report&&<><div className="notice"><strong>{report.status}</strong> · {report.scope}<p>Verification ID: {report.verification_id}</p></div>
  {report.modules.map(m=><details className="panel" key={m.module}><summary>{m.name} · {m.status} · {m.execution_mode??"Not reported"}</summary><pre>{JSON.stringify(m,null,2)}</pre></details>)}
  <p>{report.limitations.join(" · ")}</p><button onClick={()=>{const u=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=u;a.download="controlled-assurance-benchmark.json";a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}}>Download controlled benchmark report</button></>}
 </section>
}
