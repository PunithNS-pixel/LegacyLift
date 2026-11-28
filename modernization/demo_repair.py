"""Explicit synthetic mutation and repair demonstration; no generated code execution."""
import argparse
import json
import re
from . import demo_review,semantic,artifacts
from .llm import proposal,complete,sha,fingerprint
from modern_bank.pool import bank_connection,close_pool

def repair_demo(original,files,context,n=500,provider=complete):
    before=demo_review.compare(original,n)
    if before["failed"] or not before["mutation_detected"]:
        raise ValueError("baseline or deliberate mutation check failed")
    mutant,count=re.subn(r">=\s*1000000\b","> 1000000",original["python_code"])
    if count!=1: raise ValueError("expected one reviewed threshold expression")
    counterexample=before["deliberate_mutation_demo"]
    repaired=proposal(files,"bank-core.cbl",True,
        previous=mutant,counterexamples=[counterexample],provider=provider,prepared_context=context)
    if repaired["evidence"]["previous_python_sha256"]!=sha(mutant) or repaired["evidence"]["counterexamples_sha256"]!=fingerprint([counterexample]):
        raise ValueError("repair evidence mismatch")
    report={"original_proposal_id":original["proposal_id"],
        "repair_proposal_id":repaired["proposal_id"],
        "deliberate_mutant_sha256":sha(mutant),"counterexample":counterexample,
        "counterexamples_sha256":fingerprint([counterexample]),
        "model":repaired["evidence"]["model"],"baseline_tests":before["tests"],
        "baseline_passed":before["passed"],"deployment_allowed":False,
        "scope":"deliberate synthetic threshold mutation, reviewed AST fixture only; not formal assurance"}
    if not demo_review.matches_reviewed(repaired["python_code"]):
        report.update(status="manual_review_required",repaired_code=repaired["python_code"])
        return repaired,report
    after=demo_review.compare(repaired,n)
    report.update(status="sampled_repair_passed" if not after["failed"] else "repair_failed",
        repaired_tests=after["tests"],repaired_passed=after["passed"],
        repaired_failed=after["failed"],counterexamples=after["counterexamples"],
        repaired_python_sha256=after["python_sha256"])
    return repaired,report

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--run",required=True)
    parser.add_argument("--tests",type=int,default=500)
    parser.add_argument("--consent",action="store_true",help="send synthetic source and counterexample to configured model")
    args=parser.parse_args()
    if not args.consent: parser.error("--consent is required")
    try:
        with bank_connection() as conn:
            row=conn.execute("""SELECT p.artifact,j.repository_id FROM ll_modern.run_units u
                JOIN ll_modern.jobs j ON j.job_id=u.job_id
                JOIN ll_modern.proposals p ON p.proposal_id=j.proposal_id
                WHERE u.run_id=%s AND j.request->>'entry'='bank-core.cbl'
                AND j.status='succeeded'""",(args.run,)).fetchone()
            if not row: raise SystemExit("no successful banking core proposal for this run")
            repo=semantic.load(conn,row["repository_id"])
            context=semantic.context(conn,row["repository_id"],"bank-core.cbl","banking interest threshold behavior",True)
        repaired,report=repair_demo(row["artifact"],repo["files"],context,args.tests)
        with bank_connection() as conn:
            artifacts.save(conn,repaired,row["repository_id"])
        print(json.dumps(report,indent=2))
        if report["status"]!="sampled_repair_passed": raise SystemExit(2)
    finally: close_pool()

if __name__=="__main__": main()
