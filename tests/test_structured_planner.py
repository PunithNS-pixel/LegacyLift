from pathlib import Path
from fastapi.testclient import TestClient
from modernization.api import app
from modernization.structured import parse
from modernization.planner import plan
ROOT=Path(__file__).resolve().parents[1]

def test_interest_ast():
    source=(ROOT/"legacy/cobol/interest.cbl").read_text()
    result=parse(source,"interest.cbl")
    assert result["status"]=="parsed_subset"
    rule=result["rules"][0]
    assert rule["condition"]=={"left":"BALANCE-PAISE","operator":">=","right":"1000000"}
    assert rule["then"][0]["expression"]=="BALANCE-PAISE * 5 / 100"
    assert rule["else"][0]["expression"]=="BALANCE-PAISE * 3 / 100"
    assert result["verification_status"]=="unverified"

def test_unsupported():
    source=(ROOT/"legacy/cobol/interest.cbl").read_text()
    result=parse(source.replace("display interest-paise","PERFORM SOME-PARAGRAPH"))
    assert result["status"]=="review_required"
    assert any("unsupported" in d["reason"] for d in result["diagnostics"])

def test_unclosed_and_unknown():
    source=(ROOT/"legacy/cobol/interest.cbl").read_text()
    assert parse(source.replace("end-if",""))["status"]=="review_required"
    assert parse(source.replace("display interest-paise","display unknown-field"))["status"]=="review_required"

def test_dependency_order_and_transitive_block():
    files={"a.cbl":'PROGRAM-ID. A. CALL "B".',"b.cbl":'PROGRAM-ID. B. CALL VARIABLE.',
           "other.cbl":"PROGRAM-ID. OTHER."}
    result=plan(files)
    by_file={u["files"][0]:u for u in result["units"]}
    assert by_file["a.cbl"]["wave"]>by_file["b.cbl"]["wave"]
    assert by_file["a.cbl"]["status"]==by_file["b.cbl"]["status"]=="review_required"
    assert by_file["other.cbl"]["status"]=="planned_not_verified"

def test_cycle():
    result=plan({"a.cbl":'PROGRAM-ID. A. CALL "B".',"b.cbl":'PROGRAM-ID. B. CALL "A".'})
    assert len(result["units"])==1
    assert result["units"][0]["circular"]
    assert result["units"][0]["status"]=="review_required"

def test_large_chain():
    files={f"p{i}.cbl":f'PROGRAM-ID. P{i}.'+(f' CALL "P{i+1}".' if i<1199 else "") for i in range(1200)}
    result=plan(files)
    assert len(result["waves"])==1200
    assert result["review_required"]==0

def test_endpoints():
    client=TestClient(app)
    result=client.post("/api/parse",json={"source":(ROOT/"legacy/cobol/interest.cbl").read_text()})
    assert result.status_code==200 and result.json()["rules"]
    result=client.post("/api/plan",json={"files":{"a.cbl":"PROGRAM-ID. A."}})
    assert result.status_code==200 and result.json()["total_files"]==1
