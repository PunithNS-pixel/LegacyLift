"""Preliminary, narrow demonstration checks, not independent assurance.

Never execute model-generated code. Compare its AST to a manually reviewed
fixture and execute only that trusted fixture, using a compiled bundled COBOL
program as the behavioral oracle. Other Python shapes require human review.
"""
import argparse
import ast
import json
import random
import subprocess
import tempfile
from pathlib import Path
from .llm import sha,fingerprint
from modern_bank.pool import bank_connection,close_pool

MAX=999999999999
SOURCE=Path(__file__).resolve().parents[1]/"legacy/cobol/bank-core.cbl"

# Manually reviewed copy of the observed Qwen output, not a generic interpreter.
def bank_core(operation_name, source_balance, target_balance, amount_paise):
    new_source = source_balance
    new_target = target_balance
    result_code = 'OK'
    if operation_name == 'DEPOSIT':
        if amount_paise == 0:
            result_code = 'INVALID_AMOUNT'
        else:
            new_source += amount_paise
    elif operation_name == 'WITHDRAW':
        if amount_paise == 0:
            result_code = 'INVALID_AMOUNT'
        elif amount_paise > source_balance:
            result_code = 'INSUFFICIENT_FUNDS'
        else:
            new_source -= amount_paise
    elif operation_name == 'TRANSFER':
        if amount_paise == 0:
            result_code = 'INVALID_AMOUNT'
        elif amount_paise > source_balance:
            result_code = 'INSUFFICIENT_FUNDS'
        else:
            new_source -= amount_paise
            new_target += amount_paise
    elif operation_name == 'INTEREST':
        if amount_paise != 0:
            result_code = 'INVALID_AMOUNT'
        else:
            if source_balance >= 1000000:
                interest_paise = source_balance * 5 // 100
            else:
                interest_paise = source_balance * 3 // 100
            new_source += interest_paise
    elif operation_name != 'DEPOSIT' and operation_name != 'WITHDRAW' and operation_name != 'TRANSFER' and operation_name != 'INTEREST':
        result_code = 'INVALID_OPERATION'
    if new_source > 999999999999 or new_target > 999999999999:
        result_code = 'BALANCE_OVERFLOW'
    if result_code != 'OK':
        new_source = source_balance
        new_target = target_balance
    return result_code, new_source, new_target

def reviewed_code():
    import inspect
    return inspect.getsource(bank_core)

def matches_reviewed(code):
    if not isinstance(code,str) or len(code)>50000: return False
    try:
        return ast.dump(ast.parse(code),include_attributes=False)==ast.dump(ast.parse(reviewed_code()),include_attributes=False)
    except (SyntaxError,ValueError,RecursionError): return False

def validate(artifact,source,entry="bank-core.cbl"):
    evidence=artifact["evidence"]
    if sha(artifact["python_code"])!=evidence["python_sha256"] or fingerprint(evidence)!=artifact["proposal_id"]:
        raise ValueError("proposal provenance mismatch")
    if evidence["source_hashes"].get(entry)!=sha(source):
        raise ValueError("source hash mismatch")
    if not matches_reviewed(artifact["python_code"]):
        raise ValueError("proposal differs from reviewed fixture; manual review required")
    if artifact.get("deployment_allowed") is not False or artifact.get("status")!="unverified":
        raise ValueError("unexpected proposal status")

def cases(n=500):
    boundary=[
        ("DEPOSIT",0,0,0),("DEPOSIT",MAX,0,1),("DEPOSIT",MAX-1,0,1),
        ("WITHDRAW",0,0,1),("WITHDRAW",10,0,0),("WITHDRAW",10,0,10),("WITHDRAW",10,0,11),
        ("TRANSFER",10,MAX,1),("TRANSFER",10,MAX-1,1),("TRANSFER",10,0,11),
        ("TRANSFER",10,0,0),("TRANSFER",10,0,10),
        ("INTEREST",0,0,0),("INTEREST",999999,0,0),("INTEREST",1000000,0,0),
        ("INTEREST",1000001,0,0),("INTEREST",MAX,0,0),("INTEREST",10,0,1),
        ("UNKNOWN",1,2,0)
    ]
    if n<len(boundary) or n>2000: raise ValueError("test count must be 19..2000")
    rng=random.Random(42)
    for i in range(n-len(boundary)):
        op=rng.choice(["DEPOSIT","WITHDRAW","TRANSFER","INTEREST","UNKNOWN"])
        a=rng.randrange(MAX+1); b=rng.randrange(MAX+1)
        amount=rng.choice([0,1,a,max(0,a-1),min(MAX,a+1),rng.randrange(MAX+1)])
        if op=="INTEREST": amount=rng.choice([0,0,amount])
        boundary.append((op,a,b,amount))
    return boundary

def oracle(binary,case):
    result=subprocess.run([str(binary)],input="\n".join(map(str,case))+"\n",
        text=True,capture_output=True,check=True,timeout=5)
    status,a,b=result.stdout.strip().splitlines()
    return status.strip(),int(a),int(b)

def compare(artifact,n=500,entry="bank-core.cbl",include_samples=False):
    source=SOURCE.read_text()
    validate(artifact,source,entry)
    mismatches=[]; samples=[]
    with tempfile.TemporaryDirectory() as tmp:
        binary=Path(tmp)/"bank-core"
        subprocess.run(["cobc","-x","-free","-o",str(binary),str(SOURCE)],check=True,timeout=30)
        for case in cases(n):
            expected=oracle(binary,case)
            actual=bank_core(*case)
            item={"input":list(case),"expected":list(expected),"actual":list(actual)}
            if include_samples and len(samples)<19: samples.append(item)
            if actual!=expected: mismatches.append(item)
        # Deliberate threshold mutant, computed without running generated code.
        case=("INTEREST",1000000,0,0)
        expected=oracle(binary,case)
        mutant_actual=("OK",1000000+1000000*3//100,0)
        mutation={"input":list(case),"expected":list(expected),"actual":list(mutant_actual)}
    return {"proposal_id":artifact["proposal_id"],"source_sha256":sha(source),
        "python_sha256":artifact["evidence"]["python_sha256"],"tests":n,
        "passed":n-len(mismatches),"failed":len(mismatches),"counterexamples":mismatches[:20],
        "deliberate_mutation_demo":mutation,"mutation_detected":expected!=mutant_actual,
        "scope":"reviewed AST-equivalent fixture; canonical uppercase operation names and unsigned 12-digit paise; sampled tests, not proof",
        "deployment_allowed":False,**({"samples":samples} if include_samples else {})}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--run",required=True)
    parser.add_argument("--tests",type=int,default=500)
    args=parser.parse_args()
    try:
        with bank_connection() as conn:
            row=conn.execute("""SELECT p.artifact FROM ll_modern.run_units u
                JOIN ll_modern.jobs j ON j.job_id=u.job_id
                JOIN ll_modern.proposals p ON p.proposal_id=j.proposal_id
                WHERE u.run_id=%s AND j.request->>'entry'='bank-core.cbl'
                  AND j.status='succeeded'""",(args.run,)).fetchone()
        if not row: raise SystemExit("no successful banking core proposal for this run")
        report=compare(row["artifact"],args.tests)
        print(json.dumps(report,indent=2))
        if report["failed"]: raise SystemExit(1)
    finally: close_pool()

if __name__=="__main__": main()
