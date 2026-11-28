"""Real DB + actual Z3/COBOL verifier, deterministic model output fixture."""
from pathlib import Path
import json
import shutil
import pytest
from tests.test_postgres_bank import database
from tests.test_semantic import stub
from modernization import semantic,orchestrator,jobs,reviews,passport
from modernization.llm import sha,fingerprint,proposal
from assurance.live_verifier import verify_handoff

SOURCE=Path("legacy/cobol/interest.cbl").read_text()
GOOD="balance_paise = int(input())\nif balance_paise >= 1000000:\n    interest_paise = balance_paise * 5 // 100\nelse:\n    interest_paise = balance_paise * 3 // 100\nprint(interest_paise)\n"
BAD=GOOD.replace(">=",">")
def provider(code):
    return lambda _: (json.dumps({"python_code":code,"notes":[],"assumptions":[]}),"ci-test-double")

@pytest.mark.skipif(not shutil.which("cobc"),reason="GnuCOBOL required")
def test_live_generation_report_repair_passport(database):
    with database() as conn:
        files={"interest.cbl":SOURCE}
        repo=semantic.index(conn,files,True,stub)["repository_id"]
        run=orchestrator.start(conn,repo,{"request_id":"live","query":"translate","consent_to_send_source":True})
        rid=run["run_id"]
        orchestrator.tick(conn)
        j=jobs.claim(conn)
        a=proposal(files,"interest.cbl",True,provider=provider(BAD))
        assert jobs.finish(conn,j,a)
        orchestrator.tick(conn)
        u=reviews.overview(conn,rid)["units"][0]
        uid=u["unit_id"]
        assert reviews.source_for_unit(conn,rid,uid)["files"]==files
        failed=verify_handoff(reviews.handoff(conn,rid,uid))
        assert failed["verdict"]=="fail"
        assert failed["evidence"]["solver_status"]=="SAT"
        pending=reviews.submit(conn,rid,uid,failed)["units"][0]
        assert pending["review_status"]=="repair_pending"
        j=jobs.claim(conn)
        assert j["request"]["previous_proposal_id"]==a["proposal_id"]
        repaired=proposal(files,"interest.cbl",True,previous=BAD,counterexamples=j["request"]["counterexamples"],provider=provider(GOOD))
        assert jobs.finish(conn,j,repaired)
        good=verify_handoff(reviews.handoff(conn,rid,uid))
        assert good["verdict"]=="pass" and good["evidence"]["solver_status"]=="UNSAT"
        final=reviews.submit(conn,rid,uid,good)["units"][0]
        assert final["revision"]==1
        assert final["review_status"]=="assurance_pass_reported"
        p=passport.build(conn,rid)
        assert p["all_generated_units_have_pass_reports"]
        assert not p["deployment_allowed"]
        assert p["units"][0]["review_history"][1]["report"]["evidence"]["solver_status"]=="UNSAT"
