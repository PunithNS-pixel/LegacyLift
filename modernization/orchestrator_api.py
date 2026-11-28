from fastapi import APIRouter,Depends
from pydantic import BaseModel,Field
from modern_bank.api import auth
from .semantic_api import call
from . import orchestrator

router=APIRouter(prefix="/api",dependencies=[Depends(auth)])

class RunRequest(BaseModel):
    request_id:str=Field(min_length=1,max_length=80)
    query:str=Field(default="",max_length=4000)
    consent_to_send_source:bool=Field(default=False,strict=True)

@router.post("/repositories/{rid}/runs",status_code=202)
def start(rid:str,req:RunRequest): return call(orchestrator.start,rid,req.model_dump())

@router.get("/runs/{run_id}")
def status(run_id:str): return call(orchestrator.status,run_id)
