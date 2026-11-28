"""Durable at-least-once jobs with lease fencing; proposals are never executed."""
import uuid
from psycopg.types.json import Jsonb
from .llm import fingerprint,stable
from . import artifacts,semantic

def enqueue(conn,rid,request):
    if request.get("consent_to_send_source") is not True: raise ValueError("explicit model consent required")
    if len(stable(request))>22000: raise ValueError("job request too large")
    repo=semantic.load(conn,rid)
    if request["entry"] not in repo["files"]: raise ValueError("entry not in repository")
    previous=request.get("previous_proposal_id")
    if previous:
        if not request.get("counterexamples"): raise ValueError("repair requires counterexamples")
        old=artifacts.read(conn,previous)
        hashes=old["evidence"]["source_hashes"]
        if any(repo["manifest"].get(p)!=h for p,h in hashes.items()):
            raise ValueError("repair proposal source does not match repository")
    elif request.get("counterexamples"): raise ValueError("repair requires previous proposal ID")
    jid=fingerprint({"repository":rid,"request":request})
    with conn.transaction():
        conn.execute("INSERT INTO ll_modern.jobs(job_id,repository_id,request) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",(jid,rid,Jsonb(request)))
    return status(conn,jid)

def status(conn,jid):
    with conn.transaction():
        row=conn.execute("SELECT job_id,repository_id,status,attempts,proposal_id,error,created_at,updated_at FROM ll_modern.jobs WHERE job_id=%s",(jid,)).fetchone()
    if not row: raise KeyError("job not found")
    return row

def claim(conn,lease_seconds=900):
    token=uuid.uuid4().hex
    with conn.transaction():
        conn.execute("""UPDATE ll_modern.jobs SET status='failed',error='retry limit reached after lease expiration',lease_token=NULL,lease_until=NULL,updated_at=now()
          WHERE status='running' AND lease_until<=now() AND attempts>=3""")
        row=conn.execute("""WITH candidate AS (
          SELECT job_id FROM ll_modern.jobs WHERE attempts<3 AND
          ((status='queued' AND available_at<=now()) OR (status='running' AND lease_until<=now()))
          ORDER BY created_at,job_id FOR UPDATE SKIP LOCKED LIMIT 1)
          UPDATE ll_modern.jobs j SET status='running',attempts=j.attempts+1,lease_token=%s,
          lease_until=now()+%s*interval '1 second',updated_at=now(),error=NULL
          FROM candidate c WHERE j.job_id=c.job_id RETURNING j.*""",(token,lease_seconds)).fetchone()
    return row

def finish(conn,job,artifact):
    with conn.transaction():
        row=conn.execute("SELECT job_id FROM ll_modern.jobs WHERE job_id=%s AND status='running' AND lease_token=%s AND lease_until>now() FOR UPDATE",(job["job_id"],job["lease_token"])).fetchone()
        if not row: return False
        artifacts.save(conn,artifact,job["repository_id"])
        conn.execute("""UPDATE ll_modern.jobs SET status='succeeded',proposal_id=%s,lease_token=NULL,lease_until=NULL,updated_at=now()
                         WHERE job_id=%s""",(artifact["proposal_id"],job["job_id"]))
    return True

def fail(conn,job,error,retryable):
    retry=retryable and job["attempts"]<3
    with conn.transaction():
        row=conn.execute("""UPDATE ll_modern.jobs SET status=%s,error=%s,lease_token=NULL,lease_until=NULL,
            available_at=now()+%s*interval '1 second',updated_at=now()
            WHERE job_id=%s AND status='running' AND lease_token=%s AND lease_until>now() RETURNING job_id""",
            ("queued" if retry else "failed",error[:300],2**job["attempts"],job["job_id"],job["lease_token"])).fetchone()
    return bool(row)
