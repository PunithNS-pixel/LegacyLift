"""Deterministic ZIP of inert candidate modules and evidence, never a release."""
import io
import json
import zipfile
from . import reviews,artifacts,semantic
from .llm import sha

def build(conn,run_id):
    with conn.transaction():
        # Serialize with new review submissions; every exported proposal ID is immutable.
        if not conn.execute("SELECT run_id FROM ll_modern.runs WHERE run_id=%s FOR UPDATE",(run_id,)).fetchone():
            raise KeyError("run not found")
        run=reviews.overview(conn,run_id)
        if run["status"]!="proposals_ready": raise ValueError("generation run is incomplete or requires review")
        if any(u["review_status"]=="repair_pending" for u in run["units"]):
            raise ValueError("repair in progress")
        repo=semantic.load(conn,run["repository_id"])
        manifest={"format":"legacylift-candidate-v1","run_id":run_id,"repository_id":run["repository_id"],
            "source_manifest":repo["manifest"],"waves":run["waves"],"units":[],
            "deployment_allowed":False,"limitations":["Candidate modules are not linked or approved for execution.",
                "External assurance reports are claims, not proofs independently validated by this service."]}
        output=io.BytesIO()
        with zipfile.ZipFile(output,"w",compression=zipfile.ZIP_DEFLATED) as z:
            def add(path,content):
                info=zipfile.ZipInfo(path,date_time=(1980,1,1,0,0,0))
                info.compress_type=zipfile.ZIP_DEFLATED
                z.writestr(info,content)
            for u in run["units"]:
                item=dict(u)
                if u["state"]=="generated":
                    a=artifacts.read(conn,u["proposal_id"])
                    path=f"candidates/{u['unit_id']}.py"
                    add(path,a["python_code"])
                    add(f"evidence/{u['unit_id']}.json",json.dumps(a,sort_keys=True,indent=2))
                    item.update(candidate_path=path,candidate_sha256=sha(a["python_code"]))
                manifest["units"].append(item)
            add("manifest.json",json.dumps(manifest,sort_keys=True,indent=2))
            add("README.txt","UNVERIFIED CANDIDATE BUNDLE\nDo not import or execute these modules. Review dependencies, interfaces and independent evidence before any release.\n")
    return output.getvalue()
