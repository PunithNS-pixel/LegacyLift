"""Dedicated persistent project coordinator; no browser callbacks required."""
import os
import time
import logging
import httpx
from modern_bank.db import connect
from . import projects

log=logging.getLogger("project-worker")
def verify(rid):
    token=os.getenv("ASSURANCE_REPORT_TOKEN","")
    if len(token)<32: raise ValueError("assurance credential unavailable")
    with httpx.Client(timeout=180,trust_env=False) as c:
        r=c.post("http://assurance:8002/verify-run/"+rid,headers={"X-Assurance-Token":token})
        r.raise_for_status()

def tick(conn):
    # Session advisory lock, released on disconnect, serializes project coordinators.
    if not conn.execute("SELECT pg_try_advisory_lock(901,1) AS locked").fetchone()["locked"]: return
    try:
        p=conn.execute("SELECT * FROM ll_modern.projects WHERE status IN ('queued','active') ORDER BY CASE WHEN assessment->>'scope'='preview' THEN 0 ELSE 1 END,updated_at,project_id LIMIT 1").fetchone()
        if not p: return
        try: projects.advance(conn,p,verify)
        except Exception as exc:
            log.warning("project %s step failed: %s",p["project_id"],type(exc).__name__)
            n=p["attempts"]+1
            conn.execute("UPDATE ll_modern.projects SET status=%s,error=%s,attempts=%s,updated_at=now() WHERE project_id=%s",
                ("failed" if n>=3 else "active","Pipeline step failed: "+type(exc).__name__,n,p["project_id"]))
    finally: conn.execute("SELECT pg_advisory_unlock(901,1)")

def main():
    logging.basicConfig(level=logging.INFO)
    while True:
        try:
            with connect(autocommit=True) as conn:
                while True:
                    tick(conn);time.sleep(1)
        except Exception:
            log.warning("coordinator connection unavailable; reconnecting")
            time.sleep(5)
if __name__=="__main__": main()
