from fastapi import APIRouter,Depends,Request,HTTPException,Response
from pydantic import BaseModel,Field
from starlette.concurrency import run_in_threadpool
from modern_bank.api import auth
from . import projects,profile_parts
from .semantic_api import call
from .ingestion_api import archive

router=APIRouter(prefix="/api/projects",dependencies=[Depends(auth)])
class ProjectRequest(BaseModel):
    label:str=Field(default="Migration project",max_length=200)
    repository_url:str=Field(default="",max_length=500)
    files:dict[str,str]=Field(default_factory=dict)
    consent:bool=Field(default=False,strict=True)
    profile:str=Field(default="cobol-python",max_length=30)
    scope:str=Field(default="full",max_length=10)

@router.post("",status_code=202)
def create(req:ProjectRequest):
    if not req.consent: raise HTTPException(400,"explicit source consent required")
    if bool(req.repository_url)==bool(req.files): raise HTTPException(400,"provide repository URL or source files")
    if req.repository_url:
        try: files,_=projects.fetch_github(req.repository_url,req.profile)
        except ValueError as exc: raise HTTPException(400,str(exc)) from exc
        origin=req.repository_url
    else: files,origin=req.files,"uploaded files"
    return call(projects.create,files,req.label,origin,True,req.profile,req.scope)

@router.post("/zip",status_code=202)
async def create_zip(request:Request,consent:bool=False,label:str="Repository ZIP",profile:str="cobol-python",scope:str="full"):
    if not consent: raise HTTPException(400,"explicit source consent required")
    try: suffixes=profile_parts.profile_config(profile)[0]
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc
    files,_=await archive(request,suffixes)
    return await run_in_threadpool(call,projects.create,files,label,"uploaded ZIP",True,profile,scope)

@router.get("")
def recent(): return call(projects.list_recent)

@router.get("/{pid}")
def status(pid:str): return call(projects.view,pid)

@router.get("/{pid}/source")
def source(pid:str,path:str): return call(projects.source,pid,path)

@router.post("/{pid}/retry",status_code=202)
def retry(pid:str,scope:str|None=None): return call(projects.retry,pid,scope)

@router.get("/{pid}/parts/{part_id}")
def part(pid:str,part_id:str): return call(profile_parts.artifact,pid,part_id)

@router.get("/{pid}/bundle")
def bundle(pid:str):
    return Response(call(profile_parts.bundle,pid),media_type="application/zip",
        headers={"Content-Disposition":"attachment; filename=project-candidates.zip"})

@router.post("/{pid}/retry-failed",status_code=202)
def retry_failed(pid:str,part_id:str|None=None): return call(profile_parts.retry_failed,pid,part_id)
