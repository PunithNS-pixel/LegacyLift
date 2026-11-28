from tests.test_postgres_bank import database
from tests.test_reviews import setup,report
from modernization import passport,reviews
from modernization.llm import fingerprint

def test_passport_no_release_approval(database):
    with database() as conn:
        rid=setup(conn)
        p=passport.build(conn,rid)
        assert p["generated_units"]==2
        assert p["assurance_pass_reports"]==0
        assert p["passport_sha256"]==fingerprint({k:v for k,v in p.items() if k!="passport_sha256"})
        for u in reviews.overview(conn,rid)["units"]:
            reviews.submit(conn,rid,u["unit_id"],report(u,"pass"))
        p=passport.build(conn,rid)
        assert p["all_generated_units_have_pass_reports"]
        assert not p["deployment_allowed"]
        assert p["release_status"]=="blocked_pending_independent_release_review"

def test_interfaces_no_execution():
    result=passport.interfaces("import os\nraise RuntimeError('never run')\ndef f(a,*,b): pass")
    assert result["imports"]==["os"]
    assert result["functions"][0]["arguments"]==["a"]
    assert result["top_level_non_definition"]
