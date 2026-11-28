import json
from pathlib import Path
import shutil
import subprocess
import pytest
from fastapi.testclient import TestClient
from modernization.analyzer import analyze,context_for
from modernization.reference import interest
from modernization.api import app
ROOT=Path(__file__).resolve().parents[1]
FIXTURE=json.loads((ROOT/'shared/fixtures/interest.json').read_text())
FILES={'main.cbl':'PROGRAM-ID. MAIN.\nCALL "SUB".\nCOPY ACCOUNTS.\nCALL TARGET-NAME.',
       'sub.cbl':'PROGRAM-ID. SUB.\nCALL "MAIN".', 'accounts.cpy':'01 BALANCE PIC 9(12).','other.cbl':'PROGRAM-ID. OTHER.'}

def test_graph():
    result=analyze(FILES)
    assert len(result['edges'])==3
    assert result['unresolved'][0]['reason']=='dynamic_call'
    assert len(result['nodes'])==4

def test_context_cycle():
    result=context_for(FILES,'main.cbl')
    assert set(result['files'])=={'main.cbl','sub.cbl','accounts.cpy'}
    assert len(result['unresolved'])==1

def test_budget():
    with pytest.raises(ValueError,match='context budget'): context_for(FILES,'main.cbl',1)

def test_invalid_path():
    with pytest.raises(ValueError): analyze({'../secret.cbl':'PROGRAM-ID. BAD.'})

def test_ambiguity():
    result=analyze({'a.cbl':'PROGRAM-ID. A. CALL "B".', 'b.cbl':'PROGRAM-ID. B.', 'b2.cbl':'PROGRAM-ID. B.'})
    assert result['unresolved'][0]['reason']=='ambiguous'

@pytest.mark.parametrize('case',FIXTURE['cases'])
def test_interest(case): assert interest(case['balance_paise'])==case['expected_interest_paise']

def test_http():
    client=TestClient(app)
    assert client.get('/health').status_code==200
    assert client.post('/api/analyze',json={'files':FILES}).json()['edges']
    assert client.post('/api/reference/interest',json={'balance_paise':1000000}).json()['interest_paise']==50000
    assert client.post('/api/reference/interest',json={'balance_paise':-1}).status_code==422

@pytest.mark.skipif(not shutil.which('cobc'),reason='GnuCOBOL not installed')
def test_real_cobol(tmp_path):
    binary=tmp_path/'interest'
    subprocess.run(['cobc','-x','-free','-o',str(binary),str(ROOT/'legacy/cobol/interest.cbl')],check=True,timeout=30)
    for case in FIXTURE['cases']:
        result=subprocess.run([str(binary)],input=str(case['balance_paise'])+'\n',capture_output=True,text=True,check=True,timeout=5)
        assert int(result.stdout.strip())==case['expected_interest_paise']==interest(case['balance_paise'])
