from modernization import projects,profile_parts
from modernization.routine_graph import discover
from tests.test_postgres_bank import database

def test_preview_limits_generation_not_inventory(database):
    with database() as conn:
        files={"large.cbl":"PROGRAM-ID. BIG.\n"+"DISPLAY 'x'.\n"*1000,"small.cbl":"PROGRAM-ID. SMALL."}
        pid=projects.create(conn,files,"Preview","upload",True,scope="preview")["project_id"]
        p=projects.view(conn,pid)
        assert p["assessment"]["files"]==2
        assert p["assessment"]["scope"]=="preview"
        assert p["assessment"]["total_available_parts"]>1
        assert p["assessment"]["units"]==1
        assert p["units"][0]["files"]==["small.cbl"]
        assert not p["deployment_allowed"]

def test_routine_edges_are_source_bound():
    graph=discover("bank.cbl","PROCEDURE DIVISION.\n    PERFORM CHECK-BALANCE\n    DISPLAY 'PERFORM FAKE'\n    STOP RUN.\nCHECK-BALANCE.\n    PERFORM FINISH-UP.\nFINISH-UP.\n    EXIT.\n")
    assert [(e["source"],e["target"]) for e in graph["edges"]]==[("PROCEDURE DIVISION","CHECK-BALANCE"),("CHECK-BALANCE","FINISH-UP")]
