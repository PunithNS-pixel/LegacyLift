"use client";
import {useState} from "react";
type Graph={nodes:{id:string;line:number}[];edges:{source:string;target:string;kind:string;line:number}[];scope:string};
export default function RoutineGraph({graph}:{graph:Graph}){
 const [focus,setFocus]=useState(""),[page,setPage]=useState(0);
 const visible=focus?graph.nodes.filter(n=>n.id===focus||graph.edges.some(e=>(e.source===focus&&e.target===n.id)||(e.target===focus&&e.source===n.id))):graph.nodes;
 const size=18, max=Math.max(0,Math.ceil(visible.length/size)-1),current=Math.min(page,max),nodes=visible.slice(current*size,(current+1)*size);
 const pos=new Map(nodes.map((n,i)=>[n.id,{x:22+i%3*250,y:20+Math.floor(i/3)*100}]));
 const edges=graph.edges.filter(e=>pos.has(e.source)&&pos.has(e.target));
 return <section className="panel live-workflow"><h3>Internal routine dependencies</h3><p>{graph.nodes.length} discovered routines · {graph.edges.length} direct PERFORM edges</p><small>{graph.scope}</small>
 {graph.nodes.length>0&&<><div className="live-actions"><select aria-label="Focus routine" value={focus} onChange={e=>{setFocus(e.target.value);setPage(0)}}><option value="">All routines</option>{graph.nodes.map(n=><option key={n.id}>{n.id}</option>)}</select><button disabled={current===0} onClick={()=>setPage(current-1)}>Previous</button><small>{current+1}/{max+1}</small><button disabled={current>=max} onClick={()=>setPage(current+1)}>Next</button></div>
 <div className="xray-canvas"><svg viewBox={"0 0 780 "+Math.max(150,Math.ceil(nodes.length/3)*100+20)} role="group" aria-label="Routine dependency graph"><defs><marker id="routine-arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0 L8 4 L0 8Z" fill="#81b6df"/></marker></defs>{edges.map((e,i)=>{const a=pos.get(e.source)!,b=pos.get(e.target)!;return <path key={i} d={"M"+(a.x+100)+" "+(a.y+56)+" C "+(a.x+100)+" "+(a.y+82)+", "+(b.x+100)+" "+(b.y-18)+", "+(b.x+100)+" "+b.y} fill="none" stroke="#81b6df" markerEnd="url(#routine-arrow)"/>})}
 {nodes.map(n=>{const p=pos.get(n.id)!;return <g key={n.id} role="button" tabIndex={0} aria-label={n.id} onClick={()=>{setFocus(n.id);setPage(0)}} onKeyDown={e=>{if(e.key==="Enter"){setFocus(n.id);setPage(0)}}} style={{cursor:"pointer"}}><rect x={p.x} y={p.y} width="220" height="56" rx="7" fill="#19212a" stroke={focus===n.id?"#d6e8ff":"#566b82"}/><text x={p.x+10} y={p.y+22} fill="#f5f5f5" fontSize="11">{n.id.slice(0,29)}</text><text x={p.x+10} y={p.y+40} fill="#b4c1cf" fontSize="10">Line {n.line}</text><title>{n.id}</title></g>})}</svg></div><small>{edges.length} edges visible on this page; select a routine to focus its direct neighbors.</small></>}
 {graph.nodes.length===0&&<p>No supported COBOL paragraphs detected.</p>}</section>
}
