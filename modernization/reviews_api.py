import os
import secrets
from fastapi import APIRouter,Depends,Header,HTTPException,Response
from pydantic import BaseModel,Field
from typing import Literal
from modern_bank.api import auth
from .semantic_api import call
from . import reviews,candidate_bundle

router=APIRouter(prefix="/api")
class Report(BaseModel):
    proposal_id:str=Field(pattern=r"^[0-9a-f]{64}$")
    python_sha256:str=Field(pattern=r"^[0-9a-f]{64}$")
    source_hashes:dict[str,str]
    verdict:Literal["pass","fail","inconclusive"]
    verifier:str=Field(min_length=1,max_length=120)
    evidence_sha256:str=Field(pattern=r"^[0-9a-f]{64}$")
    counterexamples:list[dict]=Field(default_factory=list,max_length=30)
    evidence:dict|None=None

def assurance_auth(x_assurance_token:str=Header(default="")):
    key=os.getenv("ASSURANCE_REPORT_TOKEN","")
    bank=os.getenv("BANK_API_TOKEN","")
    if len(key)<32 or key==bank or key.startswith("REPLACE_"):
        raise HTTPException(503,"configure separate assurance report credential")
    if not secrets.compare_digest(x_assurance_token.encode(),key.encode()):
        raise HTTPException(401,"invalid assurance credential")

@router.get("/runs/{rid}/review",dependencies=[Depends(auth)])
def review(rid:str): return call(reviews.overview,rid)

@router.post("/runs/{rid}/units/{uid}/reports",dependencies=[Depends(assurance_auth)])
def submit(rid:str,uid:str,req:Report): return call(reviews.submit,rid,uid,req.model_dump())

@router.get("/runs/{rid}/bundle",dependencies=[Depends(auth)])
def bundle(rid:str):
    data=call(candidate_bundle.build,rid)
    return Response(data,media_type="application/zip",headers={"Content-Disposition":f'attachment; filename="candidate-{rid}.zip"'})

@router.get("/runs/{rid}/units/{uid}/handoff",dependencies=[Depends(assurance_auth)])
def handoff(rid:str,uid:str): return call(reviews.handoff,rid,uid)

@router.get("/assurance/runs/{rid}",dependencies=[Depends(assurance_auth)])
def assurance_run(rid:str): return call(reviews.overview,rid)

@router.get("/runs/{rid}/units/{uid}/source",dependencies=[Depends(auth)])
def unit_source(rid:str,uid:str): return call(reviews.source_for_unit,rid,uid)
