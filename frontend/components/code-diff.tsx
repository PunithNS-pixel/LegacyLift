"use client";
import {useMemo,useState} from "react";
type Row={kind:"same"|"removed"|"added";old?:number;next?:number;text:string};
export function diffLines(before:string,after:string):Row[]{
 const split=(s:string)=>s?s.replace(/\r\n/g,"\n").replace(/\n$/,"").split("\n"):[];
 const a=split(before),b=split(after),n=a.length,m=b.length;
 const rows:Row[]=[];
 // Bounded LCS, avoiding excessive memory for huge files. Large inputs use
 // a conservative replacement view, still displaying every source line.
 if((n+1)*(m+1)>1500000){
   let prefix=0;while(prefix<n&&prefix<m&&a[prefix]===b[prefix])prefix++;
   let suffix=0;while(suffix<n-prefix&&suffix<m-prefix&&a[n-1-suffix]===b[m-1-suffix])suffix++;
   for(let i=0;i<prefix;i++)rows.push({kind:"same",old:i+1,next:i+1,text:a[i]});
   for(let i=prefix;i<n-suffix;i++)rows.push({kind:"removed",old:i+1,text:a[i]});
   for(let j=prefix;j<m-suffix;j++)rows.push({kind:"added",next:j+1,text:b[j]});
   for(let k=0;k<suffix;k++)rows.push({kind:"same",old:n-suffix+k+1,next:m-suffix+k+1,text:a[n-suffix+k]});
   return rows;
 }
 const w=m+1,d=new Uint32Array((n+1)*w);
 for(let i=n-1;i>=0;i--)for(let j=m-1;j>=0;j--)d[i*w+j]=a[i]===b[j]?1+d[(i+1)*w+j+1]:Math.max(d[(i+1)*w+j],d[i*w+j+1]);
 let i=0,j=0;while(i<n||j<m){
   if(i<n&&j<m&&a[i]===b[j]){rows.push({kind:"same",old:i+1,next:j+1,text:a[i]});i++;j++}
   else if(i<n&&(j===m||d[(i+1)*w+j]>=d[i*w+j+1])){rows.push({kind:"removed",old:i+1,text:a[i++]})}
   else{rows.push({kind:"added",next:j+1,text:b[j++]})}
 }return rows;
}
export default function CodeDiff({before,after,offset=0,target}:{before:string;after:string;offset?:number;target:string}){
 const [mode,setMode]=useState<"diff"|"split">("diff"),[changes,setChanges]=useState(false);
 const rows=useMemo(()=>diffLines(before,after),[before,after]);
 const adds=rows.filter(r=>r.kind==="added").length,removes=rows.filter(r=>r.kind==="removed").length;
 return <div className="panel live-workflow"><div className="bar"><h3>Source code diff</h3><div className="live-actions"><strong className="diff-added">+{adds} lines</strong><strong className="diff-removed">−{removes} lines</strong></div></div>
 <div className="live-actions"><button aria-pressed={mode==="diff"} onClick={()=>setMode("diff")}>Unified diff</button><button aria-pressed={mode==="split"} onClick={()=>setMode("split")}>Side by side</button>{mode==="diff"&&<label className="live-check"><input type="checkbox" checked={changes} onChange={e=>setChanges(e.target.checked)}/> Changes only</label>}</div>
 <small>Textual line comparison, not a measure of functional equivalence. Cross-language translations may replace most lines. Large comparisons use a conservative replacement view.</small>
 {mode==="split"?<div className="live-code"><div><small>ORIGINAL SOURCE</small><pre>{before}</pre></div><div><small>GENERATED {target}</small><pre>{after}</pre></div></div>:<div className="diff-scroll" role="region" aria-label="Line by line diff"><table className="diff-table"><thead><tr><th>Old</th><th>New</th><th></th><th>Code</th></tr></thead><tbody>{rows.filter(r=>!changes||r.kind!=="same").map((r,i)=><tr key={i} className={"diff-"+r.kind}><td>{r.old===undefined?"":r.old+offset}</td><td>{r.next??""}</td><td>{r.kind==="added"?"+":r.kind==="removed"?"−":" "}</td><td><code>{r.text||" "}</code></td></tr>)}</tbody></table></div>}</div>
}
