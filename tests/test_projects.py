import pytest
from tests.test_postgres_bank import database
from tests.test_semantic import stub
from modernization import projects,semantic,jobs,orchestrator,reviews
from modernization.llm import sha,fingerprint

def test_public_repo_url():
    assert projects.github_archive_url("https://github.com/example/repo.git")=="https://codeload.github.com/example/repo/zip/HEAD"
    for url in ("http://github.com/a/b","https://github.com.evil/a/b","https://github.com/a/b/tree/main","https://user@github.com/a/b","https://github.com/a/.."):
        with pytest.raises(ValueError): projects.github_archive_url(url)

def test_project_lifecycle(database):
    with database() as conn:
        files={"a.cbl":"PROGRAM-ID. A."}
        pid=projects.create(conn,files,"demo","uploaded",True)["project_id"]
        def index(c,f,consent): return semantic.index(c,f,consent,stub)
        projects.advance(conn,projects.row_for(conn,pid),lambda _:None,index)
        p=projects.view(conn,pid)
        rid=p["runs"][0]["run_id"]
        orchestrator.tick(conn)
        job=jobs.claim(conn)
        code="print(1)"
        e={"source_hashes":{"a.cbl":sha(files["a.cbl"])},"python_sha256":sha(code)}
        a={"proposal_id":fingerprint(e),"evidence":e,"python_code":code,"status":"unverified","deployment_allowed":False}
        assert jobs.finish(conn,job,a)
        orchestrator.tick(conn)
        def verify(run):
            assert run==rid
            u=reviews.overview(conn,rid)["units"][0]
            reviews.submit(conn,rid,u["unit_id"],{**{k:u[k] for k in ("proposal_id","python_sha256","source_hashes")},"verdict":"pass","verifier":"test-double","evidence_sha256":"a"*64,"counterexamples":[]})
        projects.advance(conn,projects.row_for(conn,pid),verify,index)
        projects.advance(conn,projects.row_for(conn,pid),verify,index)
        v=projects.view(conn,pid)
        assert v["status"]=="complete" and v["generated"]==1
        assert v["review_counts"]["assurance_pass_reported"]==1
        assert not v["deployment_allowed"]
        assert projects.source(conn,pid,"a.cbl")["source"]==files["a.cbl"]
