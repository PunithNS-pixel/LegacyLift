"use client";
import {useEffect} from "react";
import Link from "next/link";
export default function ErrorPage({error,reset}:{error:Error&{digest?:string};reset:()=>void}){
 useEffect(()=>{console.error("LegacyLift workspace error",error)},[error]);
 return <main className="content"><div className="panel live-workflow"><h2>Workspace could not load</h2><p>Retry the page. Your server-side projects are preserved.</p><button onClick={reset}>Try again</button><Link href="/workspace">Return to workspace</Link><small>{error.digest??error.message}</small></div></main>
}
