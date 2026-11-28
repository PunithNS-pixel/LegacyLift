export const pages = [
{id:"home",title:"Overview",heading:"Know the status. See the risks.",desc:"See your project context, available evidence and outstanding risks in one place."},
{id:"workspace",title:"Project Workspace",heading:"Gather the source. Build the context.",desc:"Bring your legacy source files and evidence together, ready for inspection."},
{id:"xray",title:"Legacy X-Ray",heading:"Trace the code. Map the connections.",desc:"Explore detected CALL and COPY dependencies and inspect the code behind each relationship."},
{id:"studio",title:"Modernization Studio",heading:"Old code. New perspectives.",desc:"Inspect legacy and proposed target code side by side, before drawing conclusions about equivalence."},
{id:"twin",title:"Digital Code Twin",heading:"Compare outputs. Examine behavior.",desc:"Review imported execution evidence and compare legacy and modern outputs for the same checks."},
{id:"reconciliation",title:"Data Reconciliation",heading:"Every record. Every difference.",desc:"Inspect imported record-level comparisons and identify discrepancies that need investigation."},
{id:"verification",title:"Formal Verification",heading:"Inspect the proof. Examine the gaps.",desc:"Review imported solver results, business-rule checks, assumptions and counterexamples."},
{id:"reliability",title:"Reliability Lab",heading:"Load. Concurrency. Recovery.",desc:"Inspect imported load, concurrency and recovery evidence to understand reported reliability."},
{id:"control",title:"Migration Control",heading:"Evidence first. Decisions second.",desc:"Review mandatory checks, unresolved findings and the current Migration Safety Gate status."},
{id:"passport",title:"Migration Passport",heading:"Capture the evidence. Carry it forward.",desc:"Inspect and export the available migration evidence as a portable JSON record."}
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
export function parseEvidence(raw:string):Evidence{const e=JSON.parse(raw);if(!sections.includes(e.section)||typeof e.provenance!=="string"||!Array.isArray(e.rows)||!e.rows.every((r:Row)=>typeof r.id==="string"&&typeof r.check==="string"&&["pass","fail","pending"].includes(r.status)&&["legacy","modern","detail"].every(k=>r[k as keyof Row]===undefined||typeof r[k as keyof Row]==="string"))|| (e.logs!==undefined&&(!Array.isArray(e.logs)||!e.logs.every((x:unknown)=>typeof x==="string"))) || (e.samples!==undefined&&(!Array.isArray(e.samples)||!e.samples.every((x:{label:string;value:number})=>typeof x.label==="string"&&Number.isFinite(x.value)))))throw new Error("Invalid evidence format. See frontend README.");return e;}
