import pytest
from pipeline import generate,extract,reconcile

def test_reproducible(tmp_path):
    generate(tmp_path/"a",20,42)
    generate(tmp_path/"b",20,42)
    assert reconcile(extract(tmp_path/"a"),extract(tmp_path/"b"))["passed"]

def test_corruption(tmp_path):
    generate(tmp_path,5)
    source=extract(tmp_path)
    target={k:list(v) for k,v in source.items()}
    a,c,b=target["accounts"][0]
    target["accounts"][0]=(a,c,b+1)
    assert not reconcile(source,target)["passed"]

def test_duplicate(tmp_path):
    generate(tmp_path,5)
    p=tmp_path/"accounts.dat"
    p.write_text(p.read_text()+p.read_text().splitlines()[0]+"\n")
    with pytest.raises(ValueError,match="duplicate"): extract(tmp_path)

def test_missing(tmp_path):
    generate(tmp_path,5)
    source=extract(tmp_path)
    target={k:list(v) for k,v in source.items()}
    target["customers"].pop()
    assert not reconcile(source,target)["passed"]
