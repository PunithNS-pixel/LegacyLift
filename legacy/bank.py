"""Trusted demo COBOL runner with a serialized, hash-chained journal.
The COBOL binary implements monetary rules; Python handles account metadata,
idempotency, durable storage and transport. Linux/macOS or Docker only.
"""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parent
MAX = 999999999999
SEED = ROOT / "records/accounts.txt"
OPS = {"DEPOSIT", "WITHDRAW", "TRANSFER", "INTEREST"}
CODES = {"OK", "INVALID_AMOUNT", "INSUFFICIENT_FUNDS", "BALANCE_OVERFLOW", "INVALID_OPERATION"}

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def validate_id(value, prefix):
    if not isinstance(value, str) or not re.fullmatch(prefix + r"-[0-9]{4}", value):
        raise ValueError("expected " + prefix + "-dddd")
    return value

def money(value):
    if type(value) is not int or not 0 <= value <= MAX:
        raise ValueError("amount outside integer paise domain")
    return value

def read_accounts(path):
    accounts = {}
    for line in path.read_text(encoding="ascii").splitlines():
        if len(line) != 30 or not line[16:28].isdigit() or line[28] not in "SC" or line[29] not in "AI":
            raise ValueError("invalid fixed-width account record")
        aid = validate_id(line[:8], "ACC")
        cid = validate_id(line[8:16], "CUS")
        if aid in accounts:
            raise ValueError("duplicate seed account")
        accounts[aid] = {"account_id":aid,"customer_id":cid,"balance_paise":money(int(line[16:28])),
                         "account_type":{"S":"SAVINGS","C":"CURRENT"}[line[28]],
                         "status":{"A":"ACTIVE","I":"INACTIVE"}[line[29]]}
    return accounts

def run_core(binary, operation, source, target, amount):
    # Only the shipped, compiled trusted binary is used; no uploaded executable.
    if operation not in OPS:
        raise ValueError("unsupported operation")
    values = [money(x) for x in (source,target,amount)]
    output = subprocess.run([str(Path(binary).resolve())],
                            input=operation+"\n"+"\n".join(map(str,values))+"\n",
                            capture_output=True,text=True,check=True,timeout=5).stdout.splitlines()
    if len(output)!=3 or output[0] not in CODES or any(not re.fullmatch(r"[0-9]{13}",x) for x in output[1:]):
        raise RuntimeError("malformed COBOL result")
    return output[0], money(int(output[1])), money(int(output[2]))

def sync_dir(path):
    fd=os.open(path,os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)

class Bank:
    def __init__(self, directory, binary=None, seed=SEED):
        self.directory=Path(directory)
        self.directory.mkdir(parents=True,exist_ok=True)
        self.seed=Path(seed)
        self.binary=Path(binary or os.environ.get("BANK_BIN","/app/bin/bank-core"))
        self.journal=self.directory/"transactions.jsonl"

    @contextlib.contextmanager
    def locked(self):
        with (self.directory/"bank.lock").open("a+b") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            try: yield
            finally: fcntl.flock(lock,fcntl.LOCK_UN)

    def load(self):
        seed_copy=self.directory/"accounts.initial.txt"
        if not seed_copy.exists():
            if self.journal.exists():
                raise RuntimeError("missing initial snapshot")
            read_accounts(self.seed)
            temp=self.directory/"accounts.initial.tmp"
            with temp.open("wb") as stream:
                stream.write(self.seed.read_bytes()); stream.flush(); os.fsync(stream.fileno())
            os.replace(temp,seed_copy); sync_dir(self.directory)
        accounts=read_accounts(seed_copy)
        head=digest({"seed_sha256":hashlib.sha256(seed_copy.read_bytes()).hexdigest()})
        history=[]; ids={}
        if self.journal.exists():
            with self.journal.open("rb") as stream:
                for raw in stream:
                    if not raw.endswith(b"\n"):
                        raise RuntimeError("incomplete journal record; recovery required")
                    record=json.loads(raw)
                    stored=record["hash"]
                    payload={k:v for k,v in record.items() if k!="hash"}
                    if (stored!=digest(payload) or payload["previous_hash"]!=head or
                        payload["sequence"]!=len(history)+1):
                        raise RuntimeError("journal integrity failure")
                    txid=record["request"]["transaction_id"]
                    if txid in ids:
                        raise RuntimeError("duplicate journal transaction")
                    for aid,change in record["changes"].items():
                        if accounts.get(aid)!=change["before"]:
                            raise RuntimeError("journal state mismatch")
                        accounts[aid]=change["after"]
                    history.append(record); ids[txid]=record; head=stored
        return accounts,history,ids,head

    def snapshot(self):
        with self.locked():
            accounts,history,_,head=self.load()
            return {"accounts":[accounts[k] for k in sorted(accounts)],"journal_sequence":len(history),"journal_hash":head}

    def history(self):
        with self.locked():
            return self.load()[1]

    def execute(self, request):
        if not isinstance(request,dict): raise ValueError("expected object")
        op=request.get("operation")
        txid=request.get("transaction_id")
        if not isinstance(txid,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",txid):
            raise ValueError("invalid transaction ID")
        aid=validate_id(request.get("source_account"),"ACC")
        if request.get("currency")!="INR": raise ValueError("expected INR")
        target=None
        if op=="CREATE":
            allowed={"operation","transaction_id","source_account","currency","customer_id","account_type"}
            if set(request)!=allowed: raise ValueError("invalid create request fields")
            validate_id(request.get("customer_id"),"CUS")
            if request.get("account_type") not in {"SAVINGS","CURRENT"}: raise ValueError("invalid account type")
        elif op in OPS:
            allowed={"operation","transaction_id","source_account","currency","amount_paise"}
            if op=="TRANSFER":
                allowed.add("target_account")
                target=validate_id(request.get("target_account"),"ACC")
                if target==aid: raise ValueError("same-account transfer")
            if set(request)!=allowed: raise ValueError("invalid transaction request fields")
            amount=money(request.get("amount_paise"))
        else:
            raise ValueError("unsupported operation")
        with self.locked():
            accounts,history,ids,head=self.load()
            if txid in ids:
                if ids[txid]["request"]!=request: raise ValueError("transaction ID reused with different request")
                return ids[txid]
            changes={}
            status="OK"
            a=accounts.get(aid)
            b=accounts.get(target)
            if op=="CREATE":
                if a is not None: status="ACCOUNT_EXISTS"
                else:
                    changes[aid]={"before":None,"after":{"account_id":aid,"customer_id":request["customer_id"],
                        "account_type":request["account_type"],"balance_paise":0,"status":"ACTIVE"}}
            elif a is None or (target and b is None):
                status="ACCOUNT_NOT_FOUND"
            elif a["status"]!="ACTIVE" or (b and b["status"]!="ACTIVE"):
                status="ACCOUNT_INACTIVE"
            else:
                status,after_a,after_b=run_core(self.binary,op,a["balance_paise"],b["balance_paise"] if b else 0,amount)
                if status=="OK":
                    changes[aid]={"before":a,"after":{**a,"balance_paise":after_a}}
                    if target:
                        changes[target]={"before":b,"after":{**b,"balance_paise":after_b}}
            payload={"sequence":len(history)+1,"previous_hash":head,"request":dict(request),"status":status,"changes":changes}
            record={**payload,"hash":digest(payload)}
            with self.journal.open("ab") as stream:
                stream.write(canonical(record)+b"\n")
                stream.flush(); os.fsync(stream.fileno())
            sync_dir(self.directory)
            return record

def main():
    parser=argparse.ArgumentParser(description="LegacyLift legacy bank")
    parser.add_argument("--state",default=os.environ.get("BANK_STATE","/app/bank-state"))
    parser.add_argument("--binary",default=os.environ.get("BANK_BIN","/app/bin/bank-core"))
    sub=parser.add_subparsers(dest="action",required=True)
    sub.add_parser("snapshot")
    sub.add_parser("history")
    tx=sub.add_parser("execute")
    tx.add_argument("request",help="JSON request, or @path to a JSON file")
    args=parser.parse_args()
    bank=Bank(args.state,args.binary)
    if args.action=="snapshot": result=bank.snapshot()
    elif args.action=="history": result=bank.history()
    else:
        raw=args.request
        result=bank.execute(json.loads(Path(raw[1:]).read_text() if raw.startswith("@") else raw))
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
