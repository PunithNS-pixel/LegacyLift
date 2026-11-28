import io
import json
import zipfile
import pytest
from tests.test_postgres_bank import database
from tests.test_semantic import stub
from modernization import reviews,orchestrator,semantic,jobs,candidate_bundle
from modernization.llm import sha,fingerprint

FILES={"alpha.cbl":"PROGRAM-ID. ALPHA.","beta.cbl":"PROGRAM-ID. BETA."}
def artifact(entry,code,previous=None,cases=None):
    evidence={"source_hashes":{entry:sha(FILES[entry])},"python_sha256":sha(code),
        "previous_python_sha256":sha(previous) if previous else None,
        "counterexamples_sha256":fingerprint(cases) if cases else None}
    return {"proposal_id":fingerprint(evidence),"evidence":evidence,"python_code":code,"status":"unverified","deployment_allowed":False}

def setup(conn):
    rid=semantic.index(conn,FILES,True,stub)["repository_id"]
    run=orchestrator.start(conn,rid,{"request_id":"review","query":"","consent_to_send_source":True})
    orchestrator.tick(conn)
    for _ in FILES:
        job=jobs.claim(conn)
        assert jobs.finish(conn,job,artifact(job["request"]["entry"],"print(0)"))
    orchestrator.tick(conn)
    return run["run_id"]

def report(unit,verdict="fail"):
    return {k:unit[k] for k in ("proposal_id","python_sha256","source_hashes")}|{
        "verdict":verdict,"verifier":"test-double","evidence_sha256":"a"*64,
        "counterexamples":[{"input":1,"expected":1,"actual":0}] if verdict=="fail" else []}

def test_repository_repair_and_package(database):
    with database() as conn:
        rid=setup(conn)
        view=reviews.overview(conn,rid)
        u,v=view["units"]
        assert view["review_counts"]=={"awaiting_assurance":2}
        failed=report(u)
        reviews.submit(conn,rid,u["unit_id"],failed)
        reviews.submit(conn,rid,u["unit_id"],failed)
        reviews.submit(conn,rid,v["unit_id"],report(v,"pass"))
        with pytest.raises(ValueError,match="repair in progress"): candidate_bundle.build(conn,rid)
        job=jobs.claim(conn)
        assert jobs.claim(conn) is None
        assert job["request"]["previous_proposal_id"]==u["proposal_id"]
        assert jobs.finish(conn,job,artifact(job["request"]["entry"],"print(1)","print(0)",failed["counterexamples"]))
        new=reviews.overview(conn,rid)
        current=next(x for x in new["units"] if x["unit_id"]==u["unit_id"])
        assert current["revision"]==1 and current["review_status"]=="awaiting_assurance"
        with pytest.raises(ValueError,match="stale"):
            reviews.submit(conn,rid,u["unit_id"],{**failed,"evidence_sha256":"b"*64})
        reviews.submit(conn,rid,u["unit_id"],report(current,"pass"))
        data=candidate_bundle.build(conn,rid)
        assert data==candidate_bundle.build(conn,rid)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            m=json.loads(z.read("manifest.json"))
            assert not m["deployment_allowed"]
            assert len(m["units"])==2
            assert z.read(f"candidates/{u['unit_id']}.py")==b"print(1)"
            assert z.read(f"candidates/{v['unit_id']}.py")==b"print(0)"
            assert all(x["review_status"]=="assurance_pass_reported" for x in m["units"])

def test_repair_limit(database):
    with database() as conn:
        rid=setup(conn)
        u=reviews.overview(conn,rid)["units"][0]
        for i in range(2):
            failed=report(u)
            reviews.submit(conn,rid,u["unit_id"],failed)
            j=jobs.claim(conn)
            assert jobs.finish(conn,j,artifact(j["request"]["entry"],f"print({i+1})",f"print({i})",failed["counterexamples"]))
            u=next(x for x in reviews.overview(conn,rid)["units"] if x["unit_id"]==u["unit_id"])
        reviews.submit(conn,rid,u["unit_id"],report(u))
        u=next(x for x in reviews.overview(conn,rid)["units"] if x["unit_id"]==u["unit_id"])
        assert u["review_status"]=="repair_limit_reached"
        assert jobs.claim(conn) is None

def test_separate_report_credential(monkeypatch):
    from modernization.reviews_api import assurance_auth
    from fastapi import HTTPException
    monkeypatch.setenv("BANK_API_TOKEN","b"*32)
    monkeypatch.setenv("ASSURANCE_REPORT_TOKEN","b"*32)
    with pytest.raises(HTTPException) as e: assurance_auth("b"*32)
    assert e.value.status_code==503
    monkeypatch.setenv("ASSURANCE_REPORT_TOKEN","a"*32)
    with pytest.raises(HTTPException) as e: assurance_auth("b"*32)
    assert e.value.status_code==401
    assurance_auth("a"*32)

def test_handoff_source_and_candidate(database):
    with database() as conn:
        rid=setup(conn)
        u=reviews.overview(conn,rid)["units"][0]
        h=reviews.handoff(conn,rid,u["unit_id"])
        assert h["sources"]=={u["files"][0]:FILES[u["files"][0]]}
        assert h["artifact"]["proposal_id"]==u["proposal_id"]
        assert not h["deployment_allowed"]
        reviews.submit(conn,rid,u["unit_id"],report(u,"pass"))
        with pytest.raises(ValueError,match="not awaiting"):
            reviews.handoff(conn,rid,u["unit_id"])
