"""Atomic modern bank service. All storage mutations occur in one transaction."""
import re
from psycopg.types.json import Jsonb
from .rules import OPS,MAX,apply

def validate(req):
    if not isinstance(req,dict): raise ValueError("expected object")
    op=req.get("operation")
    if not isinstance(op,str): raise ValueError("invalid operation")
    tx=req.get("transaction_id")
    if not isinstance(tx,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",tx): raise ValueError("invalid transaction ID")
    def account(value,prefix):
        if not isinstance(value,str) or not re.fullmatch(prefix+r"-[0-9]{4}",value): raise ValueError("invalid account/customer ID")
        return value
    aid=account(req.get("source_account"),"ACC")
    if req.get("currency")!="INR": raise ValueError("expected INR")
    target=None
    required={"operation","transaction_id","source_account","currency"}
    if op=="CREATE":
        required|={"customer_id","account_type"}
        account(req.get("customer_id"),"CUS")
        if req.get("account_type") not in ("SAVINGS","CURRENT"): raise ValueError("invalid account type")
    elif op in OPS:
        required.add("amount_paise")
        amount=req.get("amount_paise")
        if type(amount) is not int or not 0<=amount<=MAX: raise ValueError("invalid integer paise")
        if op=="TRANSFER":
            required.add("target_account"); target=account(req.get("target_account"),"ACC")
            if target==aid: raise ValueError("same-account transfer")
    else: raise ValueError("unsupported operation")
    if set(req)!=required: raise ValueError("invalid request fields")
    return op,tx,aid,target

def response(row):
    return {k:row[k] for k in ("event_id","transaction_id","request","status","changes")}

def execute(conn,req):
    op,tx,aid,target=validate(req)
    # Two namespaces. Sorted account locks cover absent rows for CREATE too.
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(901,hashtext(%s))",(tx,))
        old=conn.execute("SELECT * FROM bank.events WHERE transaction_id=%s",(tx,)).fetchone()
        if old:
            if old["request"]!=req: raise ValueError("transaction ID reused with different request")
            return response(old)
        for key in sorted({aid,target} if target else {aid}):
            conn.execute("SELECT pg_advisory_xact_lock(902,hashtext(%s))",(key,))
        rows=conn.execute("SELECT * FROM bank.accounts WHERE account_id=ANY(%s) ORDER BY account_id FOR UPDATE",
                          ([aid,target] if target else [aid],)).fetchall()
        accounts={r["account_id"]:r for r in rows}
        a,b=accounts.get(aid),accounts.get(target)
        status="OK"; changes={}
        if op=="CREATE":
            if a: status="ACCOUNT_EXISTS"
            else:
                new={"account_id":aid,"customer_id":req["customer_id"],"balance_paise":0,
                     "account_type":req["account_type"],"status":"ACTIVE"}
                conn.execute("INSERT INTO bank.accounts(account_id,customer_id,balance_paise,account_type,status) VALUES (%s,%s,%s,%s,%s)",tuple(new.values()))
                changes[aid]={"before":None,"after":new}
        elif not a or (target and not b): status="ACCOUNT_NOT_FOUND"
        elif a["status"]!="ACTIVE" or (b and b["status"]!="ACTIVE"): status="ACCOUNT_INACTIVE"
        else:
            status,after_a,after_b=apply(op,a["balance_paise"],b["balance_paise"] if b else 0,req["amount_paise"])
            if status=="OK":
                for before,after in [(a,after_a)]+([(b,after_b)] if target else []):
                    key=before["account_id"]
                    conn.execute("UPDATE bank.accounts SET balance_paise=%s WHERE account_id=%s",(after,key))
                    changes[key]={"before":before,"after":{**before,"balance_paise":after}}
        row=conn.execute("INSERT INTO bank.events(transaction_id,request,status,changes) VALUES (%s,%s,%s,%s) RETURNING *",
                         (tx,Jsonb(req),status,Jsonb(changes))).fetchone()
        for key,change in changes.items():
            before=change["before"]
            conn.execute("INSERT INTO bank.ledger(event_id,account_id,before_paise,after_paise) VALUES (%s,%s,%s,%s)",
                         (row["event_id"],key,before["balance_paise"] if before else None,change["after"]["balance_paise"]))
        return response(row)

def snapshot(conn):
    # One consistent read; IDs are NOT a CDC commit watermark.
    with conn.transaction():
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        accounts=conn.execute("SELECT * FROM bank.accounts ORDER BY account_id").fetchall()
        events=conn.execute("SELECT count(*) AS n FROM bank.events").fetchone()["n"]
        return {"accounts":accounts,"event_count":events}

def history(conn,after=0,limit=100):
    return [response(r) for r in conn.execute("SELECT * FROM bank.events WHERE event_id>%s ORDER BY event_id LIMIT %s",(after,limit)).fetchall()]
