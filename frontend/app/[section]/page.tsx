import Dashboard from "../../components/dashboard";
import {notFound} from "next/navigation";
import {pages} from "../../lib/model";
export function generateStaticParams(){return pages.filter(p=>p.id!=="home").map(p=>({section:p.id}))}
export default async function Page({params}:{params:Promise<{section:string}>}){const {section}=await params;if(!pages.some(p=>p.id===section))notFound();return <Dashboard/>}