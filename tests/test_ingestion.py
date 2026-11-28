import io
import zipfile
import pytest
from modernization.ingestion import read_archive,assess,chunks
from modernization.semantic import split_files

def archive(entries):
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,"w") as z:
        for name,content in entries: z.writestr(name,content)
    return buffer.getvalue()

def test_zip_inventory():
    f,info=read_archive(archive([("src/main.cbl","PROGRAM-ID. MAIN."),("readme.txt","ignored")]))
    assert list(f)==["src/main.cbl"]
    assert info["ignored_files"]==1

@pytest.mark.parametrize("name",["../bad.cbl","/bad.cbl","a\\bad.cbl","C:/bad.cbl"])
def test_zip_path(name):
    with pytest.raises(ValueError,match="unsafe"): read_archive(archive([(name,"x")]))

def test_duplicate_and_invalid_encoding():
    with pytest.raises(ValueError,match="duplicate"): read_archive(archive([("a.cbl","x"),("A.CBL","y")]))
    with pytest.raises(ValueError,match="UTF-8"): read_archive(archive([("a.cbl",b"\xff")]))

def test_chunk_estimate():
    for n in (1,1800,2000,2001,3800,4000,10000):
        assert chunks("a"*n)==len(split_files({"a.cbl":"a"*n}))

def test_partition_preserves_dependencies():
    files={f"p{i}.cbl":f"PROGRAM-ID. P{i}.\n"+(f'CALL "P{i-1}".' if i%2 else "") for i in range(402)}
    result=assess(files)
    assert len(result["partitions"])==3
    assert not result["blocked_components"]
    ownership={path:i for i,p in enumerate(result["partitions"]) for path in p["paths"]}
    for i in range(1,402,2): assert ownership[f"p{i}.cbl"]==ownership[f"p{i-1}.cbl"]
    assert len(ownership)==402
    assert all(len(p["unit_ids"])<=200 and p["chunks"]<=1000 for p in result["partitions"])

def test_oversized_and_unresolved():
    files={f"p{i}.cbl":f"PROGRAM-ID. P{i}.\n"+(f'CALL "P{i-1}".' if i else "") for i in range(201)}
    files["missing.cbl"]='PROGRAM-ID. BAD. CALL "MISSING".'
    result=assess(files)
    assert not result["partitions"]
    assert {x["reason"] for x in result["blocked_components"]}=={"connected_component_exceeds_runtime_limits","unresolved_or_circular_dependencies"}
