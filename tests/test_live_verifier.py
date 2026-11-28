from pathlib import Path
import shutil
import pytest
from assurance.live_verifier import verify_interest_source,verify_handoff
from modernization.llm import sha,fingerprint

SOURCE=Path("legacy/cobol/interest.cbl").read_text()
CODE="balance_paise = int(input())\nif balance_paise >= 1000000:\n    interest_paise = balance_paise * 5 // 100\nelse:\n    interest_paise = balance_paise * 3 // 100\nprint(interest_paise)\n"
def handoff(code):
    e={"source_hashes":{"interest.cbl":sha(SOURCE)},"python_sha256":sha(code)}
    return {"entry":"interest.cbl","sources":{"interest.cbl":SOURCE},"artifact":{"evidence":e,"python_code":code,"proposal_id":fingerprint(e)}}
@pytest.mark.skipif(not shutil.which("cobc"),reason="GnuCOBOL required")
def test_live_equivalence_and_mutant():
    good=verify_handoff(handoff(CODE))
    assert good["verdict"]=="pass" and good["evidence"]["solver_status"]=="UNSAT"
    bad=verify_handoff(handoff(CODE.replace(">=",">")))
    assert bad["verdict"]=="fail"
    assert {"input":1000000,"expected":50000,"actual":30000} in bad["counterexamples"]
def test_never_executes_unknown_python():
    assert verify_handoff(handoff("raise RuntimeError('never execute')"))["verdict"]=="inconclusive"
def test_provenance():
    h=handoff(CODE);h["sources"]["interest.cbl"]+=" "
    with pytest.raises(ValueError,match="fingerprint"): verify_handoff(h)

@pytest.mark.skipif(not shutil.which("cobc"),reason="GnuCOBOL required")
def test_nested_banking_fixture_samples():
    from modernization import demo_review
    source=demo_review.SOURCE.read_text()
    code=demo_review.reviewed_code()
    entry="src/bank-core.cbl"
    e={"source_hashes":{entry:sha(source)},"python_sha256":sha(code)}
    h={"entry":entry,"sources":{entry:source},"artifact":{"evidence":e,"python_code":code,
        "proposal_id":fingerprint(e),"status":"unverified","deployment_allowed":False}}
    result=verify_handoff(h)
    assert result["verdict"]=="pass"
    assert result["evidence"]["sample_count"]==500
    assert len(result["evidence"]["samples"])==19
    assert all(s["expected"]==s["actual"] for s in result["evidence"]["samples"])
