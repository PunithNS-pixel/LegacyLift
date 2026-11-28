"""Proposed assurance handoff v1. Reports are claims from a separate credential,
not formal proof validated by this service. Never execute generated code."""
from psycopg.types.json import Jsonb
from . import artifacts,jobs,orchestrator,semantic
from .llm import fingerprint,sha,stable

MAX_REPAIRS=2

def checked_artifact(conn,pid,repo,entry):
    a=artifacts.read(conn,pid)
    e=a["evidence"]
    if (a["proposal_id"]!=pid or fingerprint(e)!=pid or sha(a["python_code"])!=e["python_sha256"]
        or entry not in e["source_hashes"] or any(repo["manifest"].get(p)!=h for p,h in e["source_hashes"].items())):
        raise ValueError("proposal provenance does not match repository")
    return a

def unit_state(conn,run,unit,repo):
    result={**unit,"revision":0,"review_status":"not_available","review_history":[],"deployment_allowed":False}
    if unit["state"]!="generated": return result
    entry=unit["files"][0]
    pid=unit["proposal_id"]
    rows=conn.execute("""SELECT r.*,j.status AS repair_status,j.proposal_id AS repaired_proposal_id
        FROM ll_modern.reviews r LEFT JOIN ll_modern.jobs j ON j.job_id=r.repair_job_id
        WHERE r.run_id=%s AND r.unit_id=%s ORDER BY revision""",(run["run_id"],unit["unit_id"])).fetchall()
    result["review_status"]="awaiting_assurance"
    for row in rows:
        if row["proposal_id"]!=pid or row["revision"]!=result["revision"]:
            raise ValueError("broken repair lineage")
        result["review_history"].append({"revision":row["revision"],"proposal_id":pid,
            "report_id":row["report_id"],"report":row["report"],"repair_job_id":row["repair_job_id"],
            "repair_status":row["repair_status"]})
        if row["repair_job_id"]:
            if row["repair_status"]=="succeeded":
                repaired=checked_artifact(conn,row["repaired_proposal_id"],repo,entry)
                old=checked_artifact(conn,pid,repo,entry)
                if (repaired["evidence"]["previous_python_sha256"]!=old["evidence"]["python_sha256"]
                    or repaired["evidence"]["counterexamples_sha256"]!=fingerprint(row["report"]["counterexamples"])):
                    raise ValueError("repair evidence does not match parent")
                pid=repaired["proposal_id"]
                result["revision"]+=1
                result["review_status"]="awaiting_assurance"
            else:
                result["review_status"]="repair_failed" if row["repair_status"]=="failed" else "repair_pending"
        else:
            verdict=row["report"]["verdict"]
            result["review_status"]={"pass":"assurance_pass_reported","fail":"repair_limit_reached","inconclusive":"manual_review_required"}[verdict]
    a=checked_artifact(conn,pid,repo,entry)
    result.update(proposal_id=pid,python_sha256=a["evidence"]["python_sha256"],source_hashes=a["evidence"]["source_hashes"])
    return result

def overview(conn,run_id):
    with conn.transaction():
        run=orchestrator.status(conn,run_id)
        repo=semantic.load(conn,run["repository_id"])
        units=[unit_state(conn,run,u,repo) for u in run["units"]]
    counts={}
    for u in units:
        k=u["review_status"]
        counts[k]=counts.get(k,0)+1
    return {**run,"units":units,"review_counts":counts,
        "assurance_status":"external_reports_not_independently_validated_here","deployment_allowed":False}

def submit(conn,run_id,unit_id,report):
    if report.get("evidence") is not None and fingerprint(report["evidence"])!=report["evidence_sha256"]: raise ValueError("evidence fingerprint mismatch")
    if len(stable(report))>20000: raise ValueError("report exceeds size limit")
    if report["verdict"]=="fail":
        if not report["counterexamples"] or len(stable(report["counterexamples"]))>16000:
            raise ValueError("failed report requires bounded counterexamples")
        for case in report["counterexamples"]:
            if not {"input","expected","actual"}.issubset(case) or case["expected"]==case["actual"]:
                raise ValueError("invalid counterexample")
    elif report["counterexamples"]: raise ValueError("only failed reports may contain counterexamples")
    report_id=fingerprint({"run":run_id,"unit":unit_id,"report":report})
    with conn.transaction():
        # Serialize report submissions per run; jobs and report commit atomically.
        locked=conn.execute("SELECT run_id FROM ll_modern.runs WHERE run_id=%s FOR UPDATE",(run_id,)).fetchone()
        if not locked: raise KeyError("run not found")
        existing=conn.execute("SELECT report_id FROM ll_modern.reviews WHERE report_id=%s",(report_id,)).fetchone()
        if existing: return overview(conn,run_id)
        run=orchestrator.status(conn,run_id)
        repo=semantic.load(conn,run["repository_id"])
        unit=next((u for u in run["units"] if u["unit_id"]==unit_id),None)
        if not unit: raise KeyError("unit not found")
        current=unit_state(conn,run,unit,repo)
        if current["review_status"]!="awaiting_assurance": raise ValueError("unit not awaiting assurance")
        if (report["proposal_id"]!=current["proposal_id"] or report["python_sha256"]!=current["python_sha256"]
            or report["source_hashes"]!=current["source_hashes"]):
            raise ValueError("stale or mismatched assurance report")
        repair=None
        if report["verdict"]=="fail" and current["revision"]<MAX_REPAIRS:
            req={"entry":unit["files"][0],"query":"Repair behavior using supplied counterexamples",
                "request_id":report_id,"consent_to_send_source":True,
                "previous_proposal_id":current["proposal_id"],"counterexamples":report["counterexamples"]}
            repair=jobs.enqueue(conn,run["repository_id"],req)["job_id"]
        conn.execute("""INSERT INTO ll_modern.reviews(run_id,unit_id,revision,proposal_id,report_id,report,repair_job_id)
            VALUES (%s,%s,%s,%s,%s,%s,%s)""",(run_id,unit_id,current["revision"],current["proposal_id"],report_id,Jsonb(report),repair))
    return overview(conn,run_id)

def handoff(conn,run_id,unit_id):
    with conn.transaction():
        run=orchestrator.status(conn,run_id)
        unit=next((u for u in run["units"] if u["unit_id"]==unit_id),None)
        if not unit: raise KeyError("unit not found")
        repo=semantic.load(conn,run["repository_id"])
        current=unit_state(conn,run,unit,repo)
        if current["review_status"]!="awaiting_assurance":
            raise ValueError("unit not awaiting assurance")
        artifact=checked_artifact(conn,current["proposal_id"],repo,unit["files"][0])
        sources={p:repo["files"][p] for p in current["source_hashes"]}
        if any(sha(s)!=current["source_hashes"][p] for p,s in sources.items()):
            raise ValueError("source content does not match manifest")
        return {"run_id":run_id,"unit_id":unit_id,"repository_id":run["repository_id"],
            "entry":unit["files"][0],"revision":current["revision"],
            "sources":sources,"artifact":artifact,"deployment_allowed":False}

def source_for_unit(conn,run_id,unit_id):
    with conn.transaction():
        run=orchestrator.status(conn,run_id)
        unit=next((u for u in run["units"] if u["unit_id"]==unit_id),None)
        if unit is None: raise KeyError("unit not found")
        repo=semantic.load(conn,run["repository_id"])
        result={p:repo["files"][p] for p in unit["files"]}
        if any(sha(v)!=repo["manifest"][p] for p,v in result.items()):
            raise ValueError("source content does not match manifest")
        return {"files":result,"unit_id":unit_id}
