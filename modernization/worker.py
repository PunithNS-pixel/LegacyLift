"""Separate worker process; no arbitrary code execution."""
import logging
import time
import psycopg
from psycopg_pool import PoolTimeout,TooManyRequests
from modern_bank.pool import bank_connection,close_pool
from . import jobs,semantic,artifacts,orchestrator
from .llm import proposal,ConfigurationError,ModelError

log=logging.getLogger("legacy-worker")

def work_once():
    with bank_connection() as conn:
        orchestrator.tick(conn)
        job=jobs.claim(conn)
    if not job: return False
    req=job["request"]
    rid=job["repository_id"]
    try:
        with bank_connection() as conn:
            repo=semantic.load(conn,rid)
            ctx=semantic.context(conn,rid,req["entry"],req["query"] or repo["files"][req["entry"]][:4000],True)
            old=artifacts.read(conn,req["previous_proposal_id"])["python_code"] if req.get("previous_proposal_id") else None
        artifact=proposal(repo["files"],req["entry"],True,req["query"],previous=old,
                          counterexamples=req.get("counterexamples"),prepared_context=ctx)
        with bank_connection() as conn: jobs.finish(conn,job,artifact)
    except (ValueError,KeyError,ConfigurationError) as exc:
        log.warning("job %s rejected: %s",job["job_id"],type(exc).__name__)
        with bank_connection() as conn: jobs.fail(conn,job,"invalid request or provider configuration",False)
    except ModelError as exc:
        # Adapter messages are fixed diagnostics, not provider payloads or source.
        log.warning("job %s model failure: %s",job["job_id"],str(exc))
        with bank_connection() as conn: jobs.fail(conn,job,str(exc),True)
    except (psycopg.Error,PoolTimeout,TooManyRequests) as exc:
        log.warning("job %s transient failure: %s",job["job_id"],type(exc).__name__)
        with bank_connection() as conn: jobs.fail(conn,job,"database or connection pool failure",True)
    return True

def main():
    logging.basicConfig(level=logging.INFO)
    try:
        while True:
            try:
                if not work_once(): time.sleep(2)
            except (psycopg.Error,PoolTimeout,TooManyRequests):
                log.warning("database unavailable; retrying")
                time.sleep(5)
    finally: close_pool()

if __name__=="__main__": main()
