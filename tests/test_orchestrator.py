from tests.test_postgres_bank import database
from tests.test_semantic import stub
from modernization import orchestrator,semantic,jobs
from modernization.llm import sha,fingerprint
import pytest

FILES={"main.cbl":'PROGRAM-ID. MAIN. CALL "SUB".',
       "sub.cbl":"PROGRAM-ID. SUB. COPY ACCOUNT.",
       "account.cpy":"01 BALANCE PIC 9(12).",
       "report.cbl":"PROGRAM-ID. REPORT."}

def request(key="run-1"):
    return {"request_id":key,"query":"interest","consent_to_send_source":True}

def artifact(entry):
    code=f"print({entry!r})"
    evidence={"source_hashes":{entry:sha(FILES[entry])},"python_sha256":sha(code)}
    return {"proposal_id":fingerprint(evidence),"evidence":evidence,"python_code":code,"status":"unverified","deployment_allowed":False}

def by_path(result):
    return {u["files"][0]:u for u in result["units"]}

def test_orchestration(database):
    with database() as conn:
        repo=semantic.index(conn,FILES,True,stub)["repository_id"]
        run=orchestrator.start(conn,repo,request())
        rid=run["run_id"]
        assert orchestrator.start(conn,repo,request())["run_id"]==rid
        orchestrator.tick(conn)
        states=by_path(orchestrator.status(conn,rid))
        assert states["account.cpy"]["state"]=="context_only"
        assert states["sub.cbl"]["state"]=="submitted"
        assert states["report.cbl"]["state"]=="submitted"
        assert states["main.cbl"]["state"]=="waiting"
        claimed=[]
        for _ in range(2):
            job=jobs.claim(conn)
            entry=job["request"]["entry"]; claimed.append(entry)
            assert jobs.finish(conn,job,artifact(entry))
        assert set(claimed)=={"sub.cbl","report.cbl"}
        orchestrator.tick(conn)
        job=jobs.claim(conn)
        assert job["request"]["entry"]=="main.cbl"
        assert jobs.finish(conn,job,artifact("main.cbl"))
        orchestrator.tick(conn)
        result=orchestrator.status(conn,rid)
        assert result["status"]=="proposals_ready"
        assert result["counts"]["generated"]==3
        assert result["deployment_allowed"] is False

def test_blocked_dependency(database):
    with database() as conn:
        repo=semantic.index(conn,FILES,True,stub)["repository_id"]
        rid=orchestrator.start(conn,repo,request())["run_id"]
        orchestrator.tick(conn)
        for _ in range(2):
            job=jobs.claim(conn)
            entry=job["request"]["entry"]
            if entry=="sub.cbl": assert jobs.fail(conn,job,"permanent",False)
            else: assert jobs.finish(conn,job,artifact(entry))
        orchestrator.tick(conn)
        result=orchestrator.status(conn,rid)
        assert result["status"]=="review_required"
        assert by_path(result)["main.cbl"]["state"]=="blocked"
        assert jobs.claim(conn) is None

def test_missing_and_consent(database):
    with database() as conn:
        repo=semantic.index(conn,{"a.cbl":'PROGRAM-ID. A. CALL "MISSING".'},True,stub)["repository_id"]
        with pytest.raises(ValueError): orchestrator.start(conn,repo,{**request(),"consent_to_send_source":False})
        rid=orchestrator.start(conn,repo,request())["run_id"]
        orchestrator.tick(conn)
        assert orchestrator.status(conn,rid)["status"]=="review_required"
        assert jobs.claim(conn) is None
