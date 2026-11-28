from fastapi import FastAPI, HTTPException
from contextlib import asynccontextmanager
from modern_bank.pool import close_pool
from pydantic import BaseModel, Field
from .analyzer import analyze, context_for
from .reference import interest

@asynccontextmanager
async def lifespan(app):
    try: yield
    finally: close_pool()

app=FastAPI(title='LegacyLift Modernization',version='0.10.0',lifespan=lifespan)
class Sources(BaseModel):
    files:dict[str,str]
class ContextRequest(Sources):
    entry:str
    max_chars:int=Field(default=60000,ge=1000,le=200000)
class InterestRequest(BaseModel):
    balance_paise:int=Field(strict=True,ge=0,le=999999999999)

@app.get('/health')
def health(): return {'status':'ok','version':'0.10.0'}

@app.post('/api/analyze')
def analyze_repository(req:Sources):
    try: return analyze(req.files)
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc

@app.post('/api/context')
def build_context(req:ContextRequest):
    try: return context_for(req.files,req.entry,req.max_chars)
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc

@app.post('/api/reference/interest')
def reference_interest(req:InterestRequest):
    return {'interest_paise':interest(req.balance_paise),'implementation':'handwritten_reference','verification_status':'not_verified_by_api'}

from .structured import parse
from .planner import plan

class ParseRequest(BaseModel):
    source:str=Field(min_length=1,max_length=200000)
    path:str=Field(default="source.cbl",min_length=1,max_length=500)

@app.post('/api/parse')
def parse_source(req:ParseRequest):
    try: return parse(req.source,req.path)
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc

@app.post('/api/plan')
def migration_plan(req:Sources):
    try: return plan(req.files)
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc

from modern_bank.api import router as bank_router
app.include_router(bank_router)

from .ai_api import router as ai_router
app.include_router(ai_router)

from .semantic_api import router as semantic_router
app.include_router(semantic_router)

from .jobs_api import router as jobs_router
app.include_router(jobs_router)

from .orchestrator_api import router as orchestration_router
app.include_router(orchestration_router)

from .reviews_api import router as reviews_router
app.include_router(reviews_router)

from .ingestion_api import router as ingestion_router
app.include_router(ingestion_router)

from .passport import build as build_passport
from .semantic_api import call as db_call
from modern_bank.api import auth as bank_auth
from fastapi import Depends

@app.get("/api/runs/{run_id}/passport",dependencies=[Depends(bank_auth)])
def migration_passport(run_id:str): return db_call(build_passport,run_id)

from .projects_api import router as projects_router
app.include_router(projects_router)
