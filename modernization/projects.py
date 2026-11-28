"""Persistent, opt-in demo project. No git checkout or repository code execution."""
import re
import uuid
from urllib.parse import urlsplit
import httpx
from psycopg.types.json import Jsonb
from . import ingestion,semantic,orchestrator,reviews
from .analyzer import analyze
from .llm import sha,fingerprint

def github_archive_url(url):
    parsed=urlsplit(url)
    if parsed.scheme!="https" or parsed.netloc!="github.com" or parsed.query or parsed.fragment:
        raise ValueError("Use a public HTTPS GitHub repository root URL")
    match=re.fullmatch(r"/([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9_.-]{1,100})/?",parsed.path)
    if not match: raise ValueError("Use https://github.com/owner/repository (not a file or branch URL)")
    owner,repo=match.groups()
    repo=repo.removesuffix(".git")
    if repo in ("",".",".."): raise ValueError("Invalid repository name")
    return f"https://codeload.github.com/{owner}/{repo}/zip/HEAD"

def fetch_github(url):
    target=github_archive_url(url)
    data=bytearray()
    try:
        with httpx.Client(timeout=httpx.Timeout(60,connect=10),follow_redirects=False,trust_env=False) as client:
            with client.stream("GET",target) as response:
                response.raise_for_status()
                for part in response.iter_bytes():
                    if len(data)+len(part)>ingestion.MAX_ARCHIVE: raise ValueError("Repository ZIP exceeds 24 MB")
                    data.extend(part)
    except httpx.HTTPError as exc: raise ValueError("Public GitHub download failed; check URL or upload a ZIP") from exc
    files,info=ingestion.read_archive(bytes(data))
    # GitHub zipball includes a single repository-root directory. Preserve other paths.
    roots={p.split("/",1)[0] for p in files}
    if len(roots)==1 and all("/" in p for p in files):
        files={p.split("/",1)[1]:s for p,s in files.items()}
    return files,info

def create(conn,files,label,origin,consent):
    if consent is not True: raise ValueError("explicit source consent required")
    assessment=ingestion.assess(files)
    graph=analyze(files)
    pid=uuid.uuid4().hex
    conn.execute("""INSERT INTO ll_modern.projects(project_id,label,origin,files,assessment,graph)
        VALUES (%s,%s,%s,%s,%s,%s)""",(pid,label[:200],origin,Jsonb(files),Jsonb(assessment),Jsonb(graph)))
    return {"project_id":pid,"status":"queued"}

def row_for(conn,pid):
    row=conn.execute("SELECT * FROM ll_modern.projects WHERE project_id=%s",(pid,)).fetchone()
    if not row: raise KeyError("project not found")
    return row

def list_recent(conn):
    return conn.execute("SELECT project_id,label,origin,status,created_at FROM ll_modern.projects ORDER BY created_at DESC LIMIT 20").fetchall()

def view(conn,pid):
    p=row_for(conn,pid)
    runs=[reviews.overview(conn,rid) for rid in p["runs"].values()]
    units=[{**u,"run_id":r["run_id"]} for r in runs for u in r["units"]]
    counts={}
    for u in units:
        k=u["review_status"]; counts[k]=counts.get(k,0)+1
    a=p["assessment"]
    return {"project_id":pid,"label":p["label"],"origin":p["origin"],"status":p["status"],"error":p["error"],
        "assessment":a,"runs":[{"run_id":r["run_id"],"status":r["status"],"review_counts":r["review_counts"]} for r in runs],
        "units":units,"review_counts":counts,"generated":sum(u["state"]=="generated" for u in units),
        "graph":p["graph"],"deployment_allowed":False,
        "data_reconciliation":"not_run","production_reliability":"not_run"}

def source(conn,pid,path):
    p=row_for(conn,pid)
    if path not in p["files"]: raise KeyError("source not found")
    s=p["files"][path]
    if sha(s)!=p["assessment"]["source_manifest"][path]: raise ValueError("source fingerprint mismatch")
    return {"path":path,"source":s}

def advance(conn,p,verify,indexer=semantic.index):
    """One bounded step; advisory lock owned by the dedicated worker session."""
    pid=p["project_id"]
    def update(**kw):
        # fixed columns, not caller-controlled identifiers
        conn.execute("""UPDATE ll_modern.projects SET runs=%s,status=%s,error=%s,attempts=%s,updated_at=now()
           WHERE project_id=%s""",(Jsonb(kw.get("runs",p["runs"])),kw.get("status","active"),kw.get("error"),kw.get("attempts",0),pid))
    for part in p["assessment"]["partitions"]:
        key=part["partition_id"]
        if key not in p["runs"]:
            selected={path:p["files"][path] for path in part["paths"]}
            repo=indexer(conn,selected,True)["repository_id"]
            run=orchestrator.start(conn,repo,{"request_id":fingerprint([pid,key]),"query":"Modernize business logic preserving behavior","consent_to_send_source":True})
            update(runs={**p["runs"],key:run["run_id"]})
            return
    waiting=False; bad=bool(p["assessment"]["blocked_components"]) or not p["runs"]
    for rid in p["runs"].values():
        run=reviews.overview(conn,rid)
        if any(u["review_status"]=="awaiting_assurance" for u in run["units"]):
            verify(rid); update(); return
        if run["status"]=="active" or any(u["review_status"]=="repair_pending" for u in run["units"]): waiting=True
        if run["status"]=="review_required" or any(u["state"]=="generated" and u["review_status"] not in ("assurance_pass_reported","awaiting_assurance","repair_pending") for u in run["units"]): bad=True
    update(status="active" if waiting else "review_required" if bad else "complete")
