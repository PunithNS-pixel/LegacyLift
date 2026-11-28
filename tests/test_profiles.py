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
        assert projects.view(conn,pid)["units"][0]["validation"] is None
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

@pytest.mark.skipif(not shutil.which("javac"),reason="JDK required")
def test_java_compiler_guided_retry(database):
    old="public class Hello { public static String message(){String s=\"hello\"; return s;} }"
    good="public class Hello { public static String message(){var s=\"hello\"; return s;} }"
    bad="public class Hello { public static String message(){return missing;} }"
    assert pp.compile_java(old,"Hello.java",8)["status"]=="passed"
    assert pp.compile_java(good,"Hello.java",17)["status"]=="passed"
    assert pp.compile_java(good,"Hello.java",8)["status"]=="failed"
    with database() as conn:
        pid=projects.create(conn,{"Hello.java":old},"Java upgrade","upload",True,"java17")["project_id"]
        pp.advance(conn,projects.row_for(conn,pid),lambda _: (json.dumps({"python_code":bad,"notes":[],"assumptions":[]}),"test"))
        assert pp.rows(conn,pid)[0]["status"]=="queued"
        def fix(messages):
            data=json.loads(messages[1]["content"])
            assert data["previous_candidate"]==bad
            assert "missing" in data["compiler_diagnostic"]
            return json.dumps({"python_code":good,"notes":[],"assumptions":[]}),"test"
        pp.advance(conn,projects.row_for(conn,pid),fix)
        part=pp.rows(conn,pid)[0]
        assert part["status"]=="generated"
        assert part["artifact"]["validation"]["status"]=="passed"
        assert part["artifact"]["compiler_attempts"][0]["validation"]["status"]=="failed"
        assert projects.view(conn,pid)["units"][0]["validation"]["status"]=="passed"
