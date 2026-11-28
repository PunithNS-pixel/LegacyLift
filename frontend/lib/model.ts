export const pages = [
{id:"home",title:"Overview",heading:"Migration overview",desc:"See your project context, available evidence and outstanding risks in one place."},
{id:"workspace",title:"Project Workspace",heading:"Project workspace",desc:"Bring your legacy source files and evidence together, ready for inspection."},
{id:"xray",title:"Legacy X-Ray",heading:"Explore legacy dependencies",desc:"Explore detected CALL and COPY dependencies and inspect the code behind each relationship."},
{id:"studio",title:"Modernization Studio",heading:"Source and target comparison",desc:"Inspect legacy and proposed target code side by side, before drawing conclusions about equivalence."},
{id:"twin",title:"Digital Code Twin",heading:"Behavioral comparison",desc:"Review imported execution evidence and compare legacy and modern outputs for the same checks."},
{id:"reconciliation",title:"Data Reconciliation",heading:"Record-level reconciliation",desc:"Inspect imported record-level comparisons and identify discrepancies that need investigation."},
{id:"verification",title:"Formal Verification",heading:"Verification evidence",desc:"Review imported solver results, business-rule checks, assumptions and counterexamples."},
{id:"reliability",title:"Reliability Lab",heading:"Reliability evidence",desc:"Inspect imported load, concurrency and recovery evidence to understand reported reliability."},
{id:"control",title:"Migration Control",heading:"Migration readiness",desc:"Review mandatory checks, unresolved findings and the current Migration Safety Gate status."},
{id:"passport",title:"Migration Passport",heading:"Migration evidence export",desc:"Inspect and export the available migration evidence as a portable JSON record."}
] as const;
export type Row={id:string;check:string;status:"pass"|"fail"|"pending";legacy?:string;modern?:string;detail?:string};
export type Evidence={section:string;rows:Row[];logs?:string[];samples?:{label:string;value:number}[];provenance:string};
export type Source={name:string;text:string};
export const sections=["twin","reconciliation","verification","reliability","control"];
export const fixture: Record<string,Evidence> = {
twin:{section:"twin",provenance:"Synthetic UI example — not executed",rows:[{id:"INT-001",check:"Interest threshold",status:"fail",legacy:"50000 paise",modern:"30000 paise",detail:"Illustrative mismatch at 1000000 paise."}],logs:["[DEMO] Example comparison; no runtime invoked."]},
reconciliation:{section:"reconciliation",provenance:"Synthetic UI example — not migrated",rows:[{id:"ACC-001",check:"Balance",status:"pass",legacy:"1000000",modern:"1000000"},{id:"ACC-002",check:"Balance",status:"fail",legacy:"5000000",modern:"4999900",detail:"Illustrative difference of 100 paise."}]},
verification:{section:"verification",provenance:"Synthetic UI example — Z3 not invoked",rows:[{id:"INT-001",check:"Interest rule equivalence",status:"fail",legacy:"50000",modern:"30000",detail:"Illustrative counterexample: balance_paise = 1000000. Solver output not available."}]},
reliability:{section:"reliability",provenance:"Synthetic UI example — not measured",rows:[{id:"LOAD",check:"Load test",status:"pending"},{id:"CONC",check:"Concurrent writes",status:"pending"},{id:"CRASH",check:"Crash recovery",status:"pending"}],samples:[{label:"10",value:30},{label:"50",value:64},{label:"100",value:120}]},
control:{section:"control",provenance:"Synthetic UI example — not an approval",rows:[{id:"INT-001",check:"Formal verification",status:"fail"},{id:"DATA",check:"Data reconciliation",status:"pending"},{id:"SHADOW",check:"Shadow execution",status:"pending"}]}
};
export function parseEvidence(raw:string):Evidence{
 const e=JSON.parse(raw);
 const isObject=(v:unknown):v is Record<string,unknown>=>typeof v==="object"&&v!==null&&!Array.isArray(v);
 const invalid=()=>new Error("Invalid evidence format. See frontend README.");
 if(!isObject(e)||typeof e.section!=="string"||!sections.includes(e.section)||typeof e.provenance!=="string"||!e.provenance.trim()||!Array.isArray(e.rows))throw invalid();
 const ids=new Set<string>();
 for(const r of e.rows){
  if(!isObject(r)||typeof r.id!=="string"||!r.id.trim()||ids.has(r.id)||typeof r.check!=="string"||!r.check.trim()||typeof r.status!=="string"||!["pass","fail","pending"].includes(r.status)||!["legacy","modern","detail"].every(k=>r[k]===undefined||typeof r[k]==="string"))throw invalid();
  ids.add(r.id);
 }
 if(e.logs!==undefined&&(!Array.isArray(e.logs)||!e.logs.every(x=>typeof x==="string")))throw invalid();
 if(e.samples!==undefined&&(!Array.isArray(e.samples)||!e.samples.every(x=>isObject(x)&&typeof x.label==="string"&&typeof x.value==="number"&&Number.isFinite(x.value))))throw invalid();
 return e as unknown as Evidence;
}
export function readWorkspace(raw:string):{files:Source[];evidence:Record<string,Evidence>}{
 const s=JSON.parse(raw);
 if(!s||!Array.isArray(s.files)||!s.evidence||typeof s.evidence!=="object"||Array.isArray(s.evidence))throw new Error("Invalid saved workspace");
 const files:Source[]=s.files;
 if(!files.every(x=>x&&typeof x.name==="string"&&x.name.trim()&&typeof x.text==="string")||new Set(files.map(x=>x.name)).size!==files.length)throw new Error("Invalid saved source files");
 const evidence:Record<string,Evidence>={};
 for(const [key,value] of Object.entries(s.evidence)){const e=parseEvidence(JSON.stringify(value));if(key!==e.section)throw new Error("Invalid saved evidence section");evidence[key]=e;}
 return {files,evidence};
}
