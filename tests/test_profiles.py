import json
import shutil
import pytest
from modernization import profile_parts as pp,projects
from tests.test_postgres_bank import database

def test_span_coverage():
    s="       IDENTIFICATION DIVISION.\n"+"       DISPLAY 'A'.\n"*1000
    files={"large.cbl":s}
    d=pp.describe(files,"cobol-python")
    assert len(d)>1 and "".join(s[x["start"]:x["end"]] for x in d)==s
    assert all(x["end"]-x["start"]<=pp.PART_CHARS for x in d)
    assert not any(x["whole_file"] for x in d)
def test_java_profile_and_compiler():
    f={"Hello.java":"public class Hello { public static String message(){return \"hello\";} }"}
    d=pp.describe(f,"java17")[0]
    def provider(messages):
        assert "Java 17" in messages[0]["content"]
        return json.dumps({"python_code":f["Hello.java"],"notes":[],"assumptions":[]}),"test"
    a=pp.generate(f,d,"java17",provider)
    assert a["extension"]==".java" and not a["deployment_allowed"]
    if shutil.which("javac"): assert a["validation"]["status"]=="passed"
def test_project_candidate_progress(database):
    with database() as conn:
        f={"Old.py":"print 'hello'\n"}
        pid=projects.create(conn,f,"Python","upload",True,"python3")["project_id"]
        p=projects.row_for(conn,pid)
        assert p["strategy"]=="candidate_parts"
        pp.advance(conn,p,lambda _: (json.dumps({"python_code":"print('hello')","notes":[],"assumptions":[]}),"test"))
        pp.advance(conn,projects.row_for(conn,pid))
        v=projects.view(conn,pid)
        assert v["generated"]==1 and v["status"]=="review_required"
        assert pp.artifact(conn,pid,v["units"][0]["unit_id"])["validation"]["status"]=="syntax_passed"
        assert pp.bundle(conn,pid)[:2]==b"PK"
        retry=projects.retry(conn,pid)
        assert retry["project_id"]!=pid
def test_profile_rejects_wrong_language():
    with pytest.raises(ValueError): pp.validate_files({"x.java":"class X {}"},"cobol-python")
