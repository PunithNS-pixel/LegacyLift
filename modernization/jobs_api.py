from fastapi import APIRouter,Depends
from pydantic import BaseModel,Field
from modern_bank.api import auth
from .semantic_api import call
from . import jobs

router=APIRouter(prefix="/api",dependencies=[Depends(auth)])

class JobRequest(BaseModel):
    entry:str=Field(min_length=1,max_length=500)
    query:str=Field(default="",max_length=4000)
    consent_to_send_source:bool=Field(default=False,strict=True)
    request_id:str=Field(min_length=1,max_length=80)
    previous_proposal_id:str|None=Field(default=None,pattern=r"^[a-f0-9]{64}$")
    counterexamples:list[dict]|None=Field(default=None,max_length=30)

@router.post("/repositories/{rid}/jobs",status_code=202)
def enqueue(rid:str,req:JobRequest): return call(jobs.enqueue,rid,req.model_dump())

@router.get("/jobs/{jid}")
def job_status(jid:str): return call(jobs.status,jid)
