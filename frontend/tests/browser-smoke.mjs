import assert from "node:assert/strict";
import { chromium } from "playwright";
const browser=await chromium.launch({headless:true});
try {
 const page=await browser.newPage();
 const errors=[];
 page.on("pageerror",e=>errors.push(e.message));
 const pid="a".repeat(32),rid="b".repeat(64),aid="c".repeat(64),uid="unit-"+"d".repeat(64);
 let created=false,queued=true,retryScenario=false,retried=false;
 const sample={input:1000000,expected:50000,actual:50000};
 const report={verdict:"pass",counterexamples:[],evidence:{method:"CI UI fixture",solver_status:"UNSAT",sample_count:1,samples:[sample]}};
 const result=()=>({project_id:pid,label:"CI test project",origin:"https://github.com/example/legacy",status:queued?"queued":"complete",error:null,
 assessment:{files:2,lines:23,units:2,partitions:[{paths:["interest.cbl","account.cpy"]}],blocked_components:[]},
 runs:queued?[]:[{run_id:rid,status:"proposals_ready",review_counts:{assurance_pass_reported:1}}],
 units:queued?[]:[{unit_id:uid,run_id:rid,files:["interest.cbl"],state:"generated",review_status:"assurance_pass_reported",revision:0,proposal_id:aid,review_history:[{report}]}],
 review_counts:queued?{}:{assurance_pass_reported:1},generated:queued?0:1,
 graph:{nodes:[{path:"interest.cbl",lines:22,program_ids:["INTEREST"]},{path:"account.cpy",lines:1,program_ids:[]}],edges:[{source:"interest.cbl",target:"account.cpy",kind:"COPY",symbol:"ACCOUNT"}],unresolved:[],limitations:["CI fixture"]},
 deployment_allowed:false,data_reconciliation:"not_run",production_reliability:"not_run"});
 await page.addInitScript(()=>{
  sessionStorage.setItem("legacylift-demo-entry","1");
  sessionStorage.setItem("legacylift-assessment-v1",JSON.stringify({company:"Example",project:"Demo",legacy:"COBOL",target:"Python",completed:true}));
 });
 await page.route("**/api/live/**",async route=>{
  const u=new URL(route.request().url());const path=u.pathname.replace("/api/live/","");
  let body;
  if(path==="projects"&&route.request().method()==="POST"){
   assert.equal(route.request().postDataJSON().repository_url,"https://github.com/example/legacy");
   assert.equal(route.request().postDataJSON().consent,true);assert.equal(route.request().postDataJSON().scope,"preview");created=true;body={project_id:pid,status:"queued"};
  }else if(path==="projects")body=created?[{project_id:pid,label:"CI test project",origin:"GitHub",status:"queued"}]:[];
  else if(path==="projects/"+pid){
    body=result();
    if(retryScenario){body.strategy="candidate_parts";body.status="active";body.units=[{unit_id:"e".repeat(64),run_id:"",files:["bad.cbl"],state:retried?"queued":"failed",review_status:"not_available",revision:0,reason:"invalid syntax",review_history:[],error_history:[{attempt:3,status:"failed",error:"invalid syntax"}]}];body.generated=0;body.review_counts={};}
  }else if(path==="projects/"+pid+"/retry-failed"){
    assert.equal(route.request().method(),"POST");assert.equal(u.searchParams.get("part_id"),"e".repeat(64));retried=true;body={project_id:pid,requeued:1};
  }
  else if(path==="projects/"+pid+"/source")body={source:"IDENTIFICATION DIVISION.",routine_graph:{nodes:[{id:"MAIN",line:1},{id:"CHECK",line:2}],edges:[{source:"MAIN",target:"CHECK",kind:"PERFORM",line:1}],scope:"CI routine fixture"}};
  else if(path==="proposals/"+aid)body={python_code:"print(50000)",evidence:{model:"CI-test-double",python_sha256:"e".repeat(64)},status:"unverified"};
  else body={};
  await route.fulfill({status:200,contentType:"application/json",body:JSON.stringify(body)});
 });
 await page.goto("http://localhost:3000/workspace");
 await page.getByRole("heading",{name:"Connect legacy repository"}).waitFor();
 await page.getByPlaceholder("https://github.com/owner/repository").fill("https://github.com/example/legacy");
 await page.getByRole("checkbox").check();
 await page.getByRole("button",{name:"Modernize legacy → Python"}).click();
 await page.getByRole("heading",{name:"CI test project"}).waitFor();
 assert.equal(created,true);
 // Initial queued response has no generated units, then transitions asynchronously.
 queued=false;
 await page.getByText("interest.cbl",{exact:true}).waitFor({timeout:12000});
 for(const [path,heading] of [["overview","Migration overview"],["xray","Explore legacy dependencies"],["studio","Source and target comparison"],["twin","Behavioral comparison"],["reconciliation","Record-level reconciliation"],["verification","Verification evidence"],["reliability","Reliability evidence"],["control","Migration readiness"],["passport","Migration evidence export"]]){
  await page.goto("http://localhost:3000/"+path);
  await page.getByRole("heading",{name:heading,exact:true}).waitFor();
  await page.getByRole("heading",{name:"CI test project"}).waitFor();
  if(path==="xray"){await page.getByRole("group",{name:"Backend dependency graph"}).waitFor();await page.getByRole("button",{name:"interest.cbl",exact:true}).click();await page.getByText("IDENTIFICATION DIVISION.",{exact:true}).waitFor();await page.getByRole("group",{name:"Routine dependency graph"}).waitFor()}
  if(path==="studio"){await page.getByText("print(50000)",{exact:true}).waitFor();await page.getByRole("region",{name:"Line by line diff"}).waitFor();await page.getByRole("button",{name:"Side by side"}).click();await page.getByText("ORIGINAL SOURCE",{exact:true}).waitFor();await page.getByRole("button",{name:"Unified diff"}).click();await page.getByRole("checkbox",{name:"Changes only"}).check();}
  if(path==="twin")await page.getByRole("cell",{name:"50000",exact:true}).first().waitFor();
  if(path==="passport")await page.getByRole("button",{name:"Candidate ZIP"}).waitFor();
 }
 retryScenario=true;
 await page.goto("http://localhost:3000/workspace");
 await page.getByRole("button",{name:"Regenerate section",exact:true}).click();
 await page.getByText("1 failed section(s) queued. Successful candidates preserved.",{exact:true}).waitFor();
 assert.equal(retried,true);
 assert.deepEqual(errors,[]);
 console.log("Browser regression passed: queued transition, X-Ray, candidate output and all 10 sidebar routes (mocked API transport).");
} finally {await browser.close()}
