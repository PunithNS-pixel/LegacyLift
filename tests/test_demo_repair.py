import json
import shutil
import pytest
from modernization import demo_review as d
from modernization.demo_repair import repair_demo
from modernization.llm import sha,fingerprint
from modernization.retrieval import retrieve

def inputs():
    code=d.reviewed_code()
    source=d.SOURCE.read_text()
    files={"bank-core.cbl":source}
    evidence={"python_sha256":sha(code),"source_hashes":{"bank-core.cbl":sha(source)}}
    original={"python_code":code,"evidence":evidence,"proposal_id":fingerprint(evidence),
              "status":"unverified","deployment_allowed":False}
    return original,files,retrieve(files,"bank-core.cbl")

@pytest.mark.skipif(not shutil.which("cobc"),reason="GnuCOBOL unavailable")
def test_repair_counterexample_and_provenance():
    original,files,context=inputs()
    def provider(messages):
        data=json.loads(messages[1]["content"])
        assert data["task"]=="repair"
        assert "> 1000000" in data["previous_python"]
        assert data["counterexamples"][0]["expected"]==["OK",1050000,0]
        assert data["counterexamples"][0]["actual"]==["OK",1030000,0]
        return json.dumps({"python_code":d.reviewed_code(),"notes":[],"assumptions":[]}),"stub"
    repaired,report=repair_demo(original,files,context,19,provider)
    assert report["status"]=="sampled_repair_passed"
    assert report["repaired_passed"]==19
    assert repaired["proposal_id"]!=original["proposal_id"]
    assert repaired["evidence"]["previous_python_sha256"]==report["deliberate_mutant_sha256"]
    assert not repaired["deployment_allowed"]

@pytest.mark.skipif(not shutil.which("cobc"),reason="GnuCOBOL unavailable")
def test_unreviewed_repair_not_executed():
    original,files,context=inputs()
    def provider(_):
        return json.dumps({"python_code":"raise RuntimeError('must never execute')","notes":[],"assumptions":[]}),"stub"
    repaired,report=repair_demo(original,files,context,19,provider)
    assert report["status"]=="manual_review_required"
    assert "repaired_passed" not in report
    assert not repaired["deployment_allowed"]
