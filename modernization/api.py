from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from .analyzer import analyze, context_for
from .reference import interest

app=FastAPI(title='LegacyLift Modernization',version='0.1.0')
class Sources(BaseModel):
    files:dict[str,str]
class ContextRequest(Sources):
    entry:str
    max_chars:int=Field(default=60000,ge=1000,le=200000)
class InterestRequest(BaseModel):
    balance_paise:int=Field(strict=True,ge=0,le=999999999999)

@app.get('/health')
def health(): return {'status':'ok','version':'0.1.0'}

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
