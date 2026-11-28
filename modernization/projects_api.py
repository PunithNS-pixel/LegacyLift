from fastapi import APIRouter,Depends,Request,HTTPException
from pydantic import BaseModel,Field
from starlette.concurrency import run_in_threadpool
from modern_bank.api import auth
from . import projects
from .semantic_api import call
from .ingestion_api import archive

router=APIRouter(prefix="/api/projects",dependencies=[Depends(auth)])
class ProjectRequest(BaseModel):
    label:str=Field(default="Migration project",max_length=200)
    repository_url:str=Field(default="",max_length=500)
    files:dict[str,str]=Field(default_factory=dict)
    consent:bool=Field(default=False,strict=True)

@router.post("",status_code=202)
def create(req:ProjectRequest):
    if not req.consent: raise HTTPException(400,"explicit source consent required")
    if bool(req.repository_url)==bool(req.files): raise HTTPException(400,"provide repository URL or source files")
    if req.repository_url:
        try: files,_=projects.fetch_github(req.repository_url)
        except ValueError as exc: raise HTTPException(400,str(exc)) from exc
        origin=req.repository_url
    else: files,origin=req.files,"uploaded files"
    return call(projects.create,files,req.label,origin,True)

@router.post("/zip",status_code=202)
async def create_zip(request:Request,consent:bool=False,label:str="Repository ZIP"):
    if not consent: raise HTTPException(400,"explicit source consent required")
    files,_=await archive(request)
    return await run_in_threadpool(call,projects.create,files,label,"uploaded ZIP",True)

@router.get("")
def recent(): return call(projects.list_recent)

@router.get("/{pid}")
def status(pid:str): return call(projects.view,pid)

@router.get("/{pid}/source")
def source(pid:str,path:str): return call(projects.source,pid,path)
