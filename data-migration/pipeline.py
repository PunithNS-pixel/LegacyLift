"""Synthetic fixed-width adapter. All monetary values are integer paise."""
import argparse, hashlib, json, random
from pathlib import Path

SCHEMAS = {
    "customers": ("customer_id", "name"),
    "accounts": ("account_id", "customer_id", "balance"),
    "transactions": ("transaction_id", "account_id", "amount"),
    "interest": ("interest_id", "account_id", "amount"),
}
WIDTHS = {"customers": (10,40), "accounts": (10,10,18), "transactions": (10,10,18), "interest": (10,10,18)}
NUMERIC = {"balance", "amount"}

def digest(rows):
    return hashlib.sha256(json.dumps(sorted(rows), separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()

def generate(root, count=100, seed=42):
    if not 1 <= count <= 9999999999:
        raise ValueError("invalid count")
    root.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    data = {k: [] for k in SCHEMAS}
    for i in range(1,count+1):
        key = f"{i:010d}"
        balance = rng.randrange(0, 2000000)
        data["customers"].append((key, f"Synthetic Customer {i}"))
        data["accounts"].append((key,key,balance))
        data["transactions"].append((key,key,balance))
        data["interest"].append((key,key,balance*(5 if balance>=1000000 else 3)//100))
    for table, rows in data.items():
        with (root / (table+".dat")).open("w", encoding="ascii") as f:
            for row in rows:
                f.write("".join(str(v).ljust(w) for v,w in zip(row,WIDTHS[table]))+"\n")

def extract(root):
    result = {}
    for table, fields in SCHEMAS.items():
        rows = []
        for n,line in enumerate((root/(table+".dat")).read_text(encoding="ascii").splitlines(),1):
            if len(line) != sum(WIDTHS[table]):
                raise ValueError(f"{table}:{n}: invalid record width")
            pos=0; row=[]
            for field,width in zip(fields,WIDTHS[table]):
                val=line[pos:pos+width].strip(); pos+=width
                if not val: raise ValueError(f"{table}:{n}: missing {field}")
                if field.endswith("_id") and (len(val)!=10 or not val.isascii() or not val.isdigit()):
                    raise ValueError(f"{table}:{n}: invalid identifier")
                row.append(int(val) if field in NUMERIC else val)
            rows.append(tuple(row))
        result[table]=rows
    validate(result)
    return result

def validate(data):
    keys={}
    for table,rows in data.items():
        keys[table]={r[0] for r in rows}
        if len(keys[table])!=len(rows): raise ValueError(f"duplicate key: {table}")
    for a,c,b in data["accounts"]:
        if c not in keys["customers"] or b<0: raise ValueError(f"invalid account {a}")
    for table in ("transactions","interest"):
        for k,a,v in data[table]:
            if a not in keys["accounts"]: raise ValueError(f"orphan {table}: {k}")
            if table=="interest" and v<0: raise ValueError("negative interest")
    balances={a:b for a,c,b in data["accounts"]}
    totals=dict.fromkeys(balances,0)
    for _,a,v in data["transactions"]: totals[a]+=v
    if totals!=balances: raise ValueError("transaction totals do not match opening balances")
    expected={a:b*(5 if b>=1000000 else 3)//100 for a,b in balances.items()}
    actual=dict.fromkeys(balances,0)
    for _,a,v in data["interest"]: actual[a]+=v
    if actual!=expected: raise ValueError("interest mismatch")

def reconcile(source,target):
    tables={}
    for table in SCHEMAS:
        a,b=source[table],target[table]
        left,right={r[0]:r for r in a},{r[0]:r for r in b}
        missing=sorted(left.keys()-right.keys()); extra=sorted(right.keys()-left.keys())
        changed=sorted(k for k in left.keys() & right.keys() if left[k]!=right[k])
        tables[table]={"source_count":len(a),"target_count":len(b),"source_hash":digest(a),"target_hash":digest(b),"missing":missing,"extra":extra,"changed":changed,"duplicate_target":len(b)-len(right),"passed":digest(a)==digest(b)}
    totals=[sum(r[2] for r in d["accounts"]) for d in (source,target)]
    return {"passed":all(t["passed"] for t in tables.values()) and totals[0]==totals[1],"source_total_paise":totals[0],"target_total_paise":totals[1],"tables":tables}

def migrate(root,dsn,report):
    import psycopg
    data=extract(root)
    with psycopg.connect(dsn) as conn:
        conn.execute(Path(__file__).with_name("schema.sql").read_text())
        conn.execute("SELECT pg_advisory_xact_lock(7812026)")
        # Dedicated snapshot schema only: transactional replacement prevents stale rows.
        conn.execute("TRUNCATE ll_data.interest, ll_data.transactions, ll_data.accounts, ll_data.customers")
        for table,fields in SCHEMAS.items():
            with conn.cursor() as cur:
                cur.executemany(f"INSERT INTO ll_data.{table} VALUES ({','.join(['%s']*len(fields))})",data[table])
        target={t:conn.execute(f"SELECT * FROM ll_data.{t}").fetchall() for t in SCHEMAS}
        result=reconcile(data,target)
        if not result["passed"]: raise RuntimeError("reconciliation failed; transaction rolled back")
    result["source_files"]={t:hashlib.sha256((root/(t+".dat")).read_bytes()).hexdigest() for t in SCHEMAS}
    report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text(json.dumps(result,indent=2))
    return result

if __name__=="__main__":
    import os
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["generate","migrate"])
    p.add_argument("--source",type=Path,default=Path("fixtures"))
    p.add_argument("--count",type=int,default=100)
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--report",type=Path,default=Path("output/reconciliation.json"))
    a=p.parse_args()
    if a.action=="generate": generate(a.source,a.count,a.seed)
    else: print(json.dumps(migrate(a.source,os.environ["DATABASE_URL"],a.report),indent=2))
