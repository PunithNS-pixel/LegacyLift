import shutil
import pytest
from modernization import demo_review as d
from modernization.llm import sha,fingerprint

def artifact(code=None):
    code=d.reviewed_code() if code is None else code
    evidence={"python_sha256":sha(code),"source_hashes":{"bank-core.cbl":sha(d.SOURCE.read_text())}}
    return {"python_code":code,"evidence":evidence,"proposal_id":fingerprint(evidence),
            "status":"unverified","deployment_allowed":False}

def test_review_rejects_untrusted_changes():
    assert d.matches_reviewed(d.reviewed_code())
    assert not d.matches_reviewed(d.reviewed_code()+"\nprint('extra')\n")
    assert not d.matches_reviewed(d.reviewed_code().replace(">= 1000000","> 1000000"))
    with pytest.raises(ValueError,match="manual review"):
        d.validate(artifact("import os"),d.SOURCE.read_text())

def test_review_checks_provenance():
    a=artifact()
    a["evidence"]["python_sha256"]="wrong"
    with pytest.raises(ValueError,match="provenance"): d.validate(a,d.SOURCE.read_text())

@pytest.mark.skipif(not shutil.which("cobc"),reason="GnuCOBOL unavailable")
def test_reviewed_fixture_against_compiled_cobol():
    result=d.compare(artifact(),100)
    assert result["passed"]==100
    assert result["failed"]==0
    assert result["mutation_detected"]
    assert result["deliberate_mutation_demo"]["expected"]==["OK",1050000,0]
    assert result["deliberate_mutation_demo"]["actual"]==["OK",1030000,0]
    assert not result["deployment_allowed"]
