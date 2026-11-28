from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from modern_bank.api import auth
from .llm import proposal,ConfigurationError,ModelError
from .retrieval import retrieve

router=APIRouter(prefix="/api",dependencies=[Depends(auth)])

class RetrievalRequest(BaseModel):
    files:dict[str,str]
    entry:str
    query:str=Field(default="",max_length=2000)

class ProposalRequest(RetrievalRequest):
    consent_to_send_source:bool=Field(default=False,strict=True)

class RepairRequest(ProposalRequest):
    previous_python:str=Field(min_length=1,max_length=50000)
    counterexamples:list[dict]=Field(min_length=1,max_length=30)

@router.post("/retrieve")
def retrieve_context(req:RetrievalRequest):
    try: return retrieve(req.files,req.entry,req.query)
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc

def generate(req,previous=None,counterexamples=None):
    try: return proposal(req.files,req.entry,req.consent_to_send_source,req.query,previous,counterexamples)
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc
    except ConfigurationError as exc: raise HTTPException(503,str(exc)) from exc
    except ModelError as exc: raise HTTPException(502,str(exc)) from exc

@router.post("/modernize")
def modernize(req:ProposalRequest): return generate(req)

@router.post("/repair")
def repair(req:RepairRequest): return generate(req,req.previous_python,req.counterexamples)
