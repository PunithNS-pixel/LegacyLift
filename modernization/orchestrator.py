"""Persistent dependency-first proposal orchestration, not release approval."""
from pathlib import PurePosixPath
from psycopg.types.json import Jsonb
from . import semantic,jobs
from .planner import plan
from .llm import fingerprint

TERMINAL={"generated","context_only","blocked","failed"}
GOOD={"generated","context_only"}
BAD={"blocked","failed"}
MAX_UNITS=200

def start(conn,rid,request):
    if request.get("consent_to_send_source") is not True:
        raise ValueError("explicit source consent required")
    repo=semantic.load(conn,rid)
    migration=plan(repo["files"])
    if len(migration["units"])>MAX_UNITS:
        raise ValueError("run exceeds 200 units; partition repository")
    run_id=fingerprint({"repository":rid,"request":request,"orchestrator":"v1"})
    with conn.transaction():
        inserted=conn.execute("""INSERT INTO ll_modern.runs(run_id,repository_id,request,plan)
            VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING run_id""",
            (run_id,rid,Jsonb(request),Jsonb(migration))).fetchone()
        if inserted:
            for unit in migration["units"]:
                blocked=unit["status"]=="review_required"
                conn.execute("""INSERT INTO ll_modern.run_units(run_id,unit_id,state,reason)
                    VALUES (%s,%s,%s,%s)""",(run_id,unit["unit_id"],"blocked" if blocked else "waiting",
                    "dependency graph requires review" if blocked else None))
    return status(conn,run_id)

def status(conn,run_id):
    with conn.transaction():
        row=conn.execute("SELECT * FROM ll_modern.runs WHERE run_id=%s",(run_id,)).fetchone()
        if not row: raise KeyError("run not found")
        states=conn.execute("""SELECT u.unit_id,u.state,u.job_id,u.reason,j.status AS job_status,j.proposal_id,j.error AS job_error,j.attempts AS job_attempts
            FROM ll_modern.run_units u LEFT JOIN ll_modern.jobs j ON j.job_id=u.job_id WHERE u.run_id=%s""",(run_id,)).fetchall()
    by_id={s["unit_id"]:s for s in states}
    units=[{**u,**by_id[u["unit_id"]]} for u in row["plan"]["units"]]
    counts={state:sum(u["state"]==state for u in units) for state in sorted(TERMINAL|{"waiting","submitted"})}
    return {"run_id":run_id,"repository_id":row["repository_id"],"status":row["status"],
            "counts":counts,"units":units,"waves":row["plan"]["waves"],
            "limitations":row["plan"]["limitations"]+["Generated proposals are not verified or linked into a complete application. Copybooks are context only. Dependencies are scheduled before dependents; generated dependency artifacts are not linked into dependent proposals."],
            "verification_status":"unverified","deployment_allowed":False}

def tick(conn):
    """Advance one active run, atomically. Multiple workers can safely call this."""
    with conn.transaction():
        run=conn.execute("""SELECT * FROM ll_modern.runs WHERE status='active'
            ORDER BY updated_at,run_id FOR UPDATE SKIP LOCKED LIMIT 1""").fetchone()
        if not run: return False
        rid=run["run_id"]
        rows=conn.execute("""SELECT u.*,j.status AS job_status FROM ll_modern.run_units u
            LEFT JOIN ll_modern.jobs j ON j.job_id=u.job_id WHERE u.run_id=%s""",(rid,)).fetchall()
        states={x["unit_id"]:x for x in rows}
        def set_state(uid,state,job_id=None,reason=None):
            conn.execute("UPDATE ll_modern.run_units SET state=%s,job_id=%s,reason=%s WHERE run_id=%s AND unit_id=%s",
                         (state,job_id,reason,rid,uid))
            states[uid].update(state=state,job_id=job_id,reason=reason)
        # Plan units are topologically ordered by wave.
        for unit in run["plan"]["units"]:
            uid=unit["unit_id"]
            state=states[uid]
            if state["state"]=="submitted":
                if state["job_status"]=="succeeded": set_state(uid,"generated",state["job_id"])
                elif state["job_status"]=="failed": set_state(uid,"failed",state["job_id"],"generation job failed")
            elif state["state"]=="waiting":
                deps=[states[d]["state"] for d in unit["dependencies"]]
                if any(d in BAD for d in deps):
                    set_state(uid,"blocked",reason="dependency failed or requires review")
                elif all(d in GOOD for d in deps):
                    entry=unit["files"][0]
                    if PurePosixPath(entry).suffix.lower()==".cpy":
                        set_state(uid,"context_only",reason="copybook supplied as source context, not standalone Python")
                    else:
                        req={"entry":entry,"query":run["request"]["query"],"request_id":fingerprint([rid,uid]),
                             "consent_to_send_source":True,"previous_proposal_id":None,"counterexamples":None}
                        job=jobs.enqueue(conn,run["repository_id"],req)
                        set_state(uid,"submitted",job["job_id"])
        values=[s["state"] for s in states.values()]
        result="active"
        if all(s in TERMINAL for s in values):
            result="review_required" if any(s in BAD for s in values) or not any(s=="generated" for s in values) else "proposals_ready"
        conn.execute("UPDATE ll_modern.runs SET status=%s,updated_at=now() WHERE run_id=%s",(result,rid))
    return True
