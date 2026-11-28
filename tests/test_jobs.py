from concurrent.futures import ThreadPoolExecutor
from tests.test_postgres_bank import database
from modernization import jobs,semantic,artifacts
from modernization.llm import fingerprint,sha
from tests.test_semantic import stub,FILES
import pytest

def req(key="request-1"):
    return {"entry":"main.cbl","query":"interest","request_id":key,"consent_to_send_source":True,
            "previous_proposal_id":None,"counterexamples":None}

def artifact():
    code="print(1)"
    evidence={"source_hashes":{p:sha(s) for p,s in FILES.items()},"python_sha256":sha(code)}
    return {"proposal_id":fingerprint(evidence),"evidence":evidence,"python_code":code,
            "status":"unverified","deployment_allowed":False}

def test_job_lifecycle(database):
    with database() as conn:
        rid=semantic.index(conn,FILES,True,stub)["repository_id"]
        first=jobs.enqueue(conn,rid,req())
        assert first["status"]=="queued"
        assert jobs.enqueue(conn,rid,req())["job_id"]==first["job_id"]
        job=jobs.claim(conn)
        assert job["attempts"]==1
        assert jobs.claim(conn) is None
        result=artifact()
        assert jobs.finish(conn,job,result)
        assert not jobs.finish(conn,job,result)
        assert jobs.status(conn,job["job_id"])["status"]=="succeeded"
        assert artifacts.read(conn,result["proposal_id"])==result
        repair={**req("repair"),"previous_proposal_id":result["proposal_id"],"counterexamples":[{"expected":1,"actual":0}]}
        assert jobs.enqueue(conn,rid,repair)["status"]=="queued"

def test_concurrent_claim(database):
    with database() as conn:
        rid=semantic.index(conn,FILES,True,stub)["repository_id"]
        jobs.enqueue(conn,rid,req())
    def worker(_):
        with database() as conn: return jobs.claim(conn)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(worker,range(2)))
    assert sum(r is not None for r in results)==1

def test_expired_lease_fencing(database):
    with database() as conn:
        rid=semantic.index(conn,FILES,True,stub)["repository_id"]
        jobs.enqueue(conn,rid,req())
        first=jobs.claim(conn,lease_seconds=0)
        second=jobs.claim(conn)
        assert second["attempts"]==2
        assert not jobs.finish(conn,first,artifact())
        assert jobs.finish(conn,second,artifact())

def test_retry_and_failure(database):
    with database() as conn:
        rid=semantic.index(conn,FILES,True,stub)["repository_id"]
        with pytest.raises(ValueError): jobs.enqueue(conn,rid,{**req(),"consent_to_send_source":False})
        jobs.enqueue(conn,rid,req())
        job=jobs.claim(conn)
        assert jobs.fail(conn,job,"temporary",True)
        assert jobs.status(conn,job["job_id"])["status"]=="queued"
        with conn.transaction():
            conn.execute("UPDATE ll_modern.jobs SET available_at=now() WHERE job_id=%s",(job["job_id"],))
        second=jobs.claim(conn)
        assert jobs.fail(conn,second,"permanent",False)
        assert jobs.status(conn,job["job_id"])["status"]=="failed"
