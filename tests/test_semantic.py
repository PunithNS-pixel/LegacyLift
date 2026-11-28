import pytest
from modernization.semantic import split_files,vector,index,search,context
from modernization.llm import ModelError
from tests.test_postgres_bank import database

FILES={"main.cbl":'PROGRAM-ID. MAIN.\nCALL "SUB".',"sub.cbl":"PROGRAM-ID. SUB.","interest.cbl":"PROGRAM-ID. INTEREST.\nCOMPUTE INTEREST = BALANCE."}

def stub(texts,query=False):
    return [[1.0 if query or "interest" in t.lower() else 0.1,0.1 if query or "interest" in t.lower() else 1.0]+[0.0]*766 for t in texts]

def test_chunks():
    assert len(split_files({"main.cbl":"a"*4000}))==3
    with pytest.raises(ModelError): vector([0]*768)
    with pytest.raises(ModelError): vector([1]*767)

def test_semantic_postgres(database):
    with database() as conn:
        a=index(conn,FILES,True,stub)
        assert a["chunk_count"]==3
        assert index(conn,FILES,True,stub)["reused"]
        hits=search(conn,a["repository_id"],"interest",True,stub)
        assert hits[0]["path"]=="interest.cbl"
        ctx=context(conn,a["repository_id"],"main.cbl","interest",True,stub)
        assert set(ctx["mandatory_paths"])=={"main.cbl","sub.cbl"}
        assert "interest.cbl" in ctx["files"]
        b=index(conn,{"other.cbl":"PROGRAM-ID. OTHER."},True,stub)
        assert all(h["path"]!="other.cbl" for h in search(conn,a["repository_id"],"interest",True,stub))
        assert b["repository_id"]!=a["repository_id"]

def test_index_consent(database):
    with database() as conn:
        with pytest.raises(ValueError,match="consent"): index(conn,FILES,False,stub)
