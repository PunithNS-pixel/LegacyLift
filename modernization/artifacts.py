from psycopg.types.json import Jsonb
from .llm import fingerprint

def save(conn,artifact,repository_id=None):
    if artifact.get("status")!="unverified" or artifact.get("deployment_allowed") is not False:
        raise ValueError("only unverified proposals may be persisted here")
    pid=artifact["proposal_id"]
    if fingerprint(artifact["evidence"])!=pid: raise ValueError("proposal fingerprint mismatch")
    with conn.transaction():
        conn.execute("INSERT INTO ll_modern.proposals(proposal_id,repository_id,artifact) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",(pid,repository_id,Jsonb(artifact)))
        row=conn.execute("SELECT artifact FROM ll_modern.proposals WHERE proposal_id=%s",(pid,)).fetchone()
        if row["artifact"]!=artifact: raise ValueError("proposal ID collision or metadata mismatch")
    return artifact

def read(conn,pid):
    with conn.transaction():
        row=conn.execute("SELECT artifact FROM ll_modern.proposals WHERE proposal_id=%s",(pid,)).fetchone()
    if not row: raise KeyError("proposal not found")
    return row["artifact"]
