"""Internal assurance service; pulls exact proposal, submits bound report."""
import os
import secrets
import threading
import httpx
from fastapi import FastAPI,Header,HTTPException
from .live_verifier import verify_handoff

app=FastAPI(title="LegacyLift live assurance")
LOCK=threading.Lock()
BASE="http://modernization:8000/api"

@app.get("/health")
def health(): return {"status":"ok","service":"live-assurance"}

@app.post("/verify-run/{rid}")
def verify_run(rid:str,x_assurance_token:str=Header(default="")):
    token=os.getenv("ASSURANCE_REPORT_TOKEN","")
    if len(token)<32 or not secrets.compare_digest(token.encode(),x_assurance_token.encode()):
        raise HTTPException(401,"assurance credential required")
    if not LOCK.acquire(blocking=False): raise HTTPException(409,"verification already running")
    try:
        with httpx.Client(headers={"X-Assurance-Token":token},timeout=90,trust_env=False) as client:
            def get(path):
                r=client.get(BASE+path); r.raise_for_status(); return r.json()
            view=get("/assurance/runs/"+rid)
            done=[]
            for unit in view["units"]:
                if unit["review_status"]!="awaiting_assurance": continue
                uid=unit["unit_id"]
                path=f"/runs/{rid}/units/{uid}"
                handoff=get(path+"/handoff")
                report=verify_handoff(handoff)
                r=client.post(BASE+path+"/reports",json=report); r.raise_for_status()
                done.append({"unit_id":uid,"verdict":report["verdict"]})
                # Bound one browser request; remaining units are handled next poll.
                if len(done)>=2: break
            return {"submitted":done,"deployment_allowed":False}
    except (httpx.HTTPError,ValueError,KeyError) as exc:
        raise HTTPException(502,"assurance handoff or report submission failed") from exc
    finally: LOCK.release()

@app.post("/fixture-benchmark")
def fixture_benchmark(x_assurance_token:str=Header(default="")):
    token=os.getenv("ASSURANCE_REPORT_TOKEN","")
    if len(token)<32 or not secrets.compare_digest(token.encode(),x_assurance_token.encode()):
        raise HTTPException(401,"assurance credential required")
    if not LOCK.acquire(blocking=False): raise HTTPException(409,"verification already running")
    try:
        from assurance.pipeline import run_pipeline
        return run_pipeline()
    except Exception as exc:
        raise HTTPException(503,"controlled fixture benchmark unavailable") from exc
    finally: LOCK.release()
