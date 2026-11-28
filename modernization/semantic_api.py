from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
import psycopg
from psycopg_pool import PoolTimeout,TooManyRequests
from modern_bank.api import auth
from modern_bank.pool import bank_connection,PoolConfigurationError
from . import semantic,artifacts
from .llm import ConfigurationError,ModelError

router=APIRouter(prefix="/api",dependencies=[Depends(auth)])
class IndexRequest(BaseModel):
    files:dict[str,str]
    consent:bool=Field(default=False,strict=True)
class SearchRequest(BaseModel):
    query:str=Field(min_length=1,max_length=4000)
    consent:bool=Field(default=False,strict=True)
class ContextRequest(SearchRequest):
    entry:str

def call(fn,*args):
    try:
        with bank_connection() as conn: return fn(conn,*args)
    except KeyError as exc: raise HTTPException(404,str(exc)) from exc
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc
    except ModelError as exc: raise HTTPException(502,str(exc)) from exc
    except (ConfigurationError,psycopg.Error,PoolTimeout,TooManyRequests,PoolConfigurationError) as exc: raise HTTPException(503,"database or embedding provider unavailable") from exc

@router.post("/repositories")
def index_repository(req:IndexRequest): return call(semantic.index,req.files,req.consent)

@router.post("/repositories/{rid}/search")
def search_repository(rid:str,req:SearchRequest): return call(semantic.search,rid,req.query,req.consent)

@router.post("/repositories/{rid}/context")
def context_repository(rid:str,req:ContextRequest): return call(semantic.context,rid,req.entry,req.query,req.consent)

@router.get("/proposals/{pid}")
def read_proposal(pid:str): return call(artifacts.read,pid)
