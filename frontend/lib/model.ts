export const pages = [
{id:"home",title:"Overview",desc:"Modernize with evidence, not assumptions."},
{id:"workspace",title:"Project Workspace",desc:"Manage source files and evidence for your migration."},
{id:"xray",title:"Legacy X-Ray",desc:"Explore dependencies and business rules."},
{id:"studio",title:"Modernization Studio",desc:"Inspect source and proposed target code side by side."},
{id:"twin",title:"Digital Code Twin",desc:"Compare independently executed source and target outputs."},
{id:"reconciliation",title:"Data Reconciliation",desc:"Inspect record-level differences and migration checks."},
{id:"verification",title:"Formal Verification",desc:"Inspect solver results, assumptions and counterexamples."},
{id:"reliability",title:"Reliability Lab",desc:"Review load, concurrency and recovery evidence."},
{id:"control",title:"Migration Control",desc:"Review mandatory checks before authorizing a migration."},
{id:"passport",title:"Migration Passport",desc:"Export the evidence currently available for review."}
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
