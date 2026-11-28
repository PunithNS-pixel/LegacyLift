import hmac
import os
import psycopg
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from .db import connect
from .service import execute,snapshot,history

def auth(x_bank_token: str = Header(default="")):
    expected=os.environ.get("BANK_API_TOKEN","")
    if len(expected)<32: raise HTTPException(503,"bank API disabled; configure token")
    if not hmac.compare_digest(expected.encode(),x_bank_token.encode()): raise HTTPException(401,"unauthorized")

router=APIRouter(prefix="/api/bank",dependencies=[Depends(auth)])

@router.get("/ready")
def ready():
    try:
        with connect() as conn:
            conn.execute("SELECT 1 FROM bank.accounts LIMIT 1")
        return {"status":"ready"}
    except psycopg.Error: raise HTTPException(503,"database unavailable")

@router.post("/transactions")
def transact(request:dict):
    try:
        with connect() as conn: return execute(conn,request)
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc
    except psycopg.Error: raise HTTPException(503,"transaction not confirmed; retry with same ID")

@router.get("/snapshot")
def accounts():
    try:
        with connect() as conn: return snapshot(conn)
    except psycopg.Error: raise HTTPException(503,"database unavailable")

@router.get("/history")
def events(after:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=500)):
    try:
        with connect() as conn: return history(conn,after,limit)
    except psycopg.Error: raise HTTPException(503,"database unavailable")
