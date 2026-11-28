"use client";
import {useEffect,useState} from "react";
import Link from "next/link";
import {usePathname,useRouter} from "next/navigation";
import {PanelLeftClose,PanelLeftOpen,LogOut,Box,FolderOpen,Network,Code2,GitCompare,Database,ShieldCheck,Activity,Workflow,FileCheck,Menu,Layers} from "lucide-react";
import {readAssessment,type Assessment,sessionKeys} from "../lib/onboarding";
import {pages} from "../lib/model";
import ProjectConsole from "./project-console";
const icons=[Box,FolderOpen,Network,Code2,GitCompare,Database,ShieldCheck,Activity,Workflow,FileCheck];
export default function Dashboard(){
 const router=useRouter(),path=usePathname(),page=pages.find(p=>p.id===path.slice(1))??pages[0];
 const [assessment,setAssessment]=useState<Assessment|null>(null),[entered,setEntered]=useState(false),[error,setError]=useState(""),[collapsed,setCollapsed]=useState(false),[menu,setMenu]=useState(false);
 useEffect(()=>{try{const a=readAssessment();if(!a?.completed||sessionStorage.getItem(sessionKeys.entry)!=="1"){router.replace(a?.completed?"/login":"/onboarding");return}setAssessment(a);setCollapsed(sessionStorage.getItem(sessionKeys.sidebar)==="1");setEntered(true)}catch{setError("Browser session storage is unavailable. Enable it to enter the local demo.")}},[router]);
 useEffect(()=>setMenu(false),[path]);
 function toggle(){setCollapsed(v=>{try{sessionStorage.setItem(sessionKeys.sidebar,v?"0":"1")}catch{}return !v})}
 if(!entered)return <div className="entry-wait" role="status">{error||"Preparing your workspace…"}</div>;
 return <div className={"shell "+(collapsed?"collapsed":"")}><aside className={menu?"sidebar open":"sidebar"}><div className="sidebar-top"><Link href="/overview" className="brand"><Layers size={25}/><div className="nav-copy">LegacyLift<small>TEAM IANI / WORKSPACE</small></div></Link></div><div className="project"><span className="project-icon">{String(assessment?.company||"L").charAt(0).toUpperCase()}</span><div className="nav-copy project-copy">{assessment?.project||"Migration workspace"}<small>{assessment?.company||"Local demo"}</small></div></div><small className="navlabel">WORKSPACE</small><nav>{pages.map((p,i)=>{const Icon=icons[i];return <Link key={p.id} href={p.id==="home"?"/overview":"/"+p.id} title={p.title} aria-current={p.id===page.id?"page":undefined} className={p.id===page.id?"active":""}><Icon size={17}/><span className="nav-copy">{p.title}</span></Link>})}</nav><div className="sidebottom"><button className="signout" onClick={()=>{try{sessionStorage.removeItem(sessionKeys.entry)}catch{}router.replace("/login")}}><LogOut size={16}/><span className="nav-copy">Leave demo</span></button><span className="nav-copy"><span className="statusdot"/> Live project workspace</span></div></aside><main><header><button className="mobile" aria-label="Toggle navigation" onClick={()=>setMenu(!menu)}><Menu/></button><button className="desktop-toggle" aria-label="Toggle sidebar" onClick={toggle}>{collapsed?<PanelLeftOpen size={18}/>:<PanelLeftClose size={18}/>}</button><span>Workspace / {page.title}</span><div className="header-right"><span className="pill">Local demo · no authentication</span></div></header><section className="content"><div className="eyebrow">Workspace / {page.title}</div><h1 className="page-heading">{page.heading}</h1><p className="subtitle">{page.desc}</p><ProjectConsole section={page.id} assessment={assessment}/><footer>LegacyLift · Team IANI <span>Evidence-first · No production authorization</span></footer></section></main></div>
}
