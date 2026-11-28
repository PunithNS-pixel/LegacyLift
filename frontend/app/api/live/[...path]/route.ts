import {NextRequest} from "next/server";
export const runtime="nodejs";
export const dynamic="force-dynamic";
const id="[a-f0-9]{64}";
const allowedGet=new RegExp("^projects(?:/[a-f0-9]{32}(?:/source|/bundle|/parts/[a-f0-9]{64})?)?$|^runs/"+id+"/(review|passport|bundle)$|^runs/"+id+"/units/unit-"+id+"/source$|^proposals/"+id+"$");
const allowedPost=new RegExp("^projects(?:/zip|/[a-f0-9]{32}/(?:retry|retry-failed))?$|^repositories$|^repositories/"+id+"/runs$|^repositories/(assess-zip|index-zip)$|^fixture-benchmark$|^verify-run/"+id+"$");
async function proxy(req:NextRequest,{params}:{params:Promise<{path:string[]}>}){
 const path=(await params).path.join("/");
 const post=req.method==="POST";
 if(!(post?allowedPost:allowedGet).test(path))return Response.json({detail:"Unknown operation"},{status:404});
 // The local demo is not a public authenticated application.
 if(post&&!["http://localhost:3000","http://127.0.0.1:3000"].includes(req.headers.get("origin")||""))return Response.json({detail:"Local origin required"},{status:403});
 const assurance=path.startsWith("verify-run/")||path==="fixture-benchmark";
 const token=process.env[assurance?"ASSURANCE_REPORT_TOKEN":"BANK_API_TOKEN"];
 if(!token||token.length<32)return Response.json({detail:"Backend credential not configured"},{status:503});
 const headers=new Headers({[assurance?"X-Assurance-Token":"X-Bank-Token"]:token});
 let body:ArrayBuffer|undefined;
 if(post){
   const reader=req.body?.getReader();const parts:Uint8Array[]=[];let length=0;
   if(reader){while(true){const {done,value}=await reader.read();if(done)break;length+=value.byteLength;if(length>24000000){await reader.cancel();return Response.json({detail:"Request too large"},{status:413})}parts.push(value)}}
   const data=new Uint8Array(length);let offset=0;for(const part of parts){data.set(part,offset);offset+=part.byteLength}body=data.buffer;
   headers.set("Content-Type",req.headers.get("content-type")||"application/json");
 }
 const url=(assurance?"http://assurance:8002/":"http://modernization:8000/api/")+path+req.nextUrl.search;
 try{
   const res=await fetch(url,{method:req.method,headers,body,cache:"no-store",signal:AbortSignal.timeout(600000)});
   const h=new Headers({"Content-Type":res.headers.get("content-type")||"application/json","Cache-Control":"no-store"});
   const disposition=res.headers.get("content-disposition");if(disposition)h.set("Content-Disposition",disposition);
   return new Response(res.body,{status:res.status,headers:h});
 }catch{return Response.json({detail:"Backend unavailable or request timed out"},{status:502})}
}
export const GET=proxy;
export const POST=proxy;
