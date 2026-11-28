import json
import shutil
import pytest
from modernization import profile_parts as pp,projects
from tests.test_postgres_bank import database

def test_whole_file_coverage():
    s="       IDENTIFICATION DIVISION.\n"+"       DISPLAY 'A'.\n"*1000
    files={"large.cbl":s}
    d=pp.describe(files,"cobol-python")
    assert len(d)==1 and d[0]["whole_file"]
    assert d[0]["start"]==0 and d[0]["end"]==len(s)
    assert d[0]["fragment_sha256"]==d[0]["source_sha256"]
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

def response(code):
    return json.dumps({"python_code":code,"notes":[],"assumptions":[]}),"test"

def test_python_compile_checks_context():
    assert pp.python_validation("return 1")["status"]=="failed"
    assert pp.python_validation("if True:\nprint(1)")["line"]==2
    assert pp.python_validation("raise RuntimeError('never executed')")["status"]=="syntax_passed"

def test_python_repair_and_targeted_retry(database):
    import zipfile,io
    with database() as conn:
        f={"A.py":"print 'a'\n","B.py":"print 'b'\n"}
        pid=projects.create(conn,f,"repair","upload",True,"python3")["project_id"]
        def step(provider): pp.advance(conn,projects.row_for(conn,pid),provider)
        bad="if True:\nprint('a')"
        step(lambda _:response(bad))
        rows=pp.rows(conn,pid)
        assert rows[0]["status"]=="queued" and rows[0]["artifact"]["validation"]["line"]==2
        def broken(messages):
            data=json.loads(messages[1]["content"])
            assert data["previous_candidate"]==bad
            assert "line 2" in data["compiler_diagnostic"]
            return response(bad)
        step(broken);step(broken)
        assert pp.rows(conn,pid)[0]["status"]=="failed"
        step(lambda _:response("print('b')"))
        step(lambda _:pytest.fail("no inference needed"))
        good=pp.rows(conn,pid)[1]["artifact"]
        view=projects.view(conn,pid)
        assert view["generated"]==1 and view["units"][0]["state"]=="failed"
        with pytest.raises(KeyError): pp.artifact(conn,pid,rows[0]["part_id"])
        with zipfile.ZipFile(io.BytesIO(pp.bundle(conn,pid))) as z:
            assert len([n for n in z.namelist() if n.endswith(".py")])==1
        assert pp.retry_failed(conn,pid,rows[0]["part_id"])["requeued"]==1
        assert pp.retry_failed(conn,pid)["requeued"]==0
        assert pp.rows(conn,pid)[1]["artifact"]==good
        def fixed(messages):
            assert json.loads(messages[1]["content"])["previous_candidate"]==bad
            return response("print('a')")
        step(fixed)
        assert projects.view(conn,pid)["generated"]==2
        assert len(pp.rows(conn,pid)[0]["error_history"])==5
        assert pp.rows(conn,pid)[1]["artifact"]==good

def test_old_failure_without_artifact_retries_with_diagnostic(database):
    with database() as conn:
        pid=projects.create(conn,{"A.py":"print 'a'"},"old","upload",True,"python3")["project_id"]
        part=pp.rows(conn,pid)[0]
        conn.execute("UPDATE ll_modern.project_parts SET status='failed',attempts=3,error='generated Python candidate has invalid syntax' WHERE project_id=%s",(pid,))
        assert pp.retry_failed(conn,pid)["requeued"]==1
        def fix(messages):
            assert "invalid syntax" in json.loads(messages[1]["content"])["previous_error"]
            return response("print('a')")
        pp.advance(conn,projects.row_for(conn,pid),fix)
        assert projects.view(conn,pid)["generated"]==1

def test_legacy_invalid_java_hidden_and_retryable(database):
    from psycopg.types.json import Jsonb
    with database() as conn:
        pid=projects.create(conn,{"A.java":"class A {}"},"old java","upload",True,"java17")["project_id"]
        d=pp.rows(conn,pid)[0]["descriptor"]
        a=pp.generate({"A.java":"class A {}"},d,"java17",lambda _:response("class A {}"))
        a["validation"]={"status":"failed","diagnostic":"old compiler error"}
        conn.execute("UPDATE ll_modern.project_parts SET status='generated',artifact=%s WHERE project_id=%s",(Jsonb(a),pid))
        view=projects.view(conn,pid)
        assert view["generated"]==0 and view["units"][0]["proposal_id"] is None
        assert pp.retry_failed(conn,pid)["requeued"]==1

def test_large_file_sent_entirely_and_repair_receives_entire_file():
    source="IDENTIFICATION DIVISION.\n"+"DISPLAY 'x'.\n"*800+"STOP RUN.\n"
    files={"large.cbl":source}
    d=pp.describe(files,"cobol-python")[0]
    def broken(messages):
        payload=json.loads(messages[1]["content"])
        assert payload["source"]==source and payload["whole_file"]
        return response("if True:\nprint(1)")
    bad=pp.generate(files,d,"cobol-python",broken)
    assert bad["validation"]["status"]=="failed"
    def fixed(messages):
        payload=json.loads(messages[1]["content"])
        assert payload["source"]==source and payload["previous_candidate"]==bad["code"]
        return response("print(1)")
    assert pp.generate(files,d,"cobol-python",fixed,bad)["validation"]["status"]=="syntax_passed"
    with pytest.raises(ValueError,match="split-file"):
        pp.generate(files,{**d,"whole_file":False,"end":6500},"cobol-python",lambda _:pytest.fail("must not call model"))

def test_old_split_plan_stops_and_restarts_as_full_files(database):
    from modernization.llm import fingerprint
    with database() as conn:
        files={"A.cbl":"PROGRAM-ID. A.\n"+"DISPLAY 'x'.\n"*800,"B.cbl":"PROGRAM-ID. B."}
        pid=projects.create(conn,files,"old","upload",True)["project_id"]
        d=pp.rows(conn,pid)[0]["descriptor"]
        # Insert a historical partial descriptor using the app role (descriptors are immutable).
        old={**d,"whole_file":False,"end":6500}
        old["part_id"]=fingerprint(old)
        pp.add_parts(conn,pid,[old])
        assert projects.view(conn,pid)["legacy_split_plan"]
        pp.advance(conn,projects.row_for(conn,pid),lambda _:pytest.fail("must not call model"))
        assert projects.view(conn,pid)["status"]=="failed"
        with pytest.raises(ValueError,match="split-file"): pp.retry_failed(conn,pid)
        new=projects.retry(conn,pid,"full")["project_id"]
        v=projects.view(conn,new)
        assert not v["legacy_split_plan"] and v["assessment"]["units"]==2
        assert all(u["descriptor"]["whole_file"] for u in v["units"])
